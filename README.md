# User CRUD API - Инструкция по установке

RESTful CRUD API для управления пользователями с PostgreSQL, развернутое в Kubernetes с использованием Helm.

## Предварительные требования

- Kubernetes кластер (Minikube, Kind, или облачный кластер)
- Helm 3.x
- kubectl
- Docker (для сборки образа)
- Nginx Ingress Controller

## Структура проекта

```
user-crud-api/
├── app/
│   ├── main.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── init.sql
├── helm/
│   └── user-crud-api/
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
│           ├── _helpers.tpl
│           ├── configmap.yaml
│           ├── secret.yaml
│           ├── deployment.yaml
│           ├── service.yaml
│           ├── ingress.yaml
│           └── migration-job.yaml
├── postgres-values.yaml
└── User_CRUD_API.postman_collection.json
```

## Шаг 1: Подготовка окружения

### Установка Nginx Ingress Controller

```bash
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.8.1/deploy/static/provider/cloud/deploy.yaml
```

### Добавление записи в /etc/hosts

```bash
echo "127.0.0.1 arch.homework" | sudo tee -a /etc/hosts
```

Для Minikube также выполните:
```bash
minikube tunnel
```

## Шаг 2: Сборка Docker образа

```bash
cd app/
docker build -t user-crud-api:1.0.0 .
```

Если используете Minikube:
```bash
eval $(minikube docker-env)
docker build -t user-crud-api:1.0.0 .
```

Для удаленного registry:
```bash
docker tag user-crud-api:1.0.0 your-registry/user-crud-api:1.0.0
docker push your-registry/user-crud-api:1.0.0
```

## Шаг 3: Установка PostgreSQL

Добавьте Bitnami Helm репозиторий:

```bash
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update
```

Установите PostgreSQL с файлом конфигурации:

```bash
helm install postgres bitnami/postgresql -f postgres-values.yaml --namespace default
```

Проверьте статус установки:

```bash
kubectl get pods | grep postgres
```

Дождитесь, пока под PostgreSQL перейдет в статус `Running`.

## Шаг 4: Применение миграций

Миграции применяются автоматически через Helm Hook Job при установке приложения. Job выполняется после установки/обновления и создает необходимые таблицы.

Для ручного применения миграций (опционально):

```bash
kubectl run migration-manual --rm -it --restart=Never \
  --image=postgres:15-alpine \
  --env="PGHOST=postgres-postgresql" \
  --env="PGPORT=5432" \
  --env="PGDATABASE=userdb" \
  --env="PGUSER=userapp" \
  --env="PGPASSWORD=userpass123" \
  -- psql -f /scripts/init.sql
```

## Шаг 5: Установка приложения через Helm

```bash
cd helm/
helm install user-crud-api ./user-crud-api --namespace default
```

Проверьте статус:

```bash
kubectl get pods
kubectl get svc
kubectl get ingress
```

### Проверка Job миграции

```bash
kubectl get jobs
kubectl logs job/user-crud-api-migration
```

## Шаг 6: Альтернативная установка через kubectl apply

Если вы хотите использовать прямое применение манифестов вместо Helm:

### 6.1. Создайте ConfigMap

```bash
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: user-crud-api-config
data:
  DB_HOST: "postgres-postgresql"
  DB_PORT: "5432"
  DB_NAME: "userdb"
EOF
```

### 6.2. Создайте Secret

```bash
kubectl apply -f - <<EOF
apiVersion: v1
kind: Secret
metadata:
  name: user-crud-api-secret
type: Opaque
stringData:
  DB_USER: "userapp"
  DB_PASSWORD: "userpass123"
EOF
```

### 6.3. Примените миграции (Job)

```bash
kubectl apply -f - <<EOF
apiVersion: batch/v1
kind: Job
metadata:
  name: user-crud-api-migration
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: migration
        image: postgres:15-alpine
        env:
        - name: PGHOST
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_HOST
        - name: PGPORT
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_PORT
        - name: PGDATABASE
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_NAME
        - name: PGUSER
          valueFrom:
            secretKeyRef:
              name: user-crud-api-secret
              key: DB_USER
        - name: PGPASSWORD
          valueFrom:
            secretKeyRef:
              name: user-crud-api-secret
              key: DB_PASSWORD
        command:
        - sh
        - -c
        - |
          until pg_isready -h \$PGHOST -p \$PGPORT -U \$PGUSER; do
            echo "Waiting for database..."
            sleep 2
          done
          
          psql <<SQL
          CREATE TABLE IF NOT EXISTS users (
              id SERIAL PRIMARY KEY,
              username VARCHAR(100) UNIQUE NOT NULL,
              email VARCHAR(255) UNIQUE NOT NULL,
              first_name VARCHAR(100),
              last_name VARCHAR(100),
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
          );
          CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
          CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
          SQL
  backoffLimit: 3
EOF
```

### 6.4. Создайте Deployment

```bash
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: user-crud-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: user-crud-api
  template:
    metadata:
      labels:
        app: user-crud-api
    spec:
      containers:
      - name: api
        image: user-crud-api:1.0.0
        imagePullPolicy: IfNotPresent
        ports:
        - containerPort: 8000
        env:
        - name: DB_HOST
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_HOST
        - name: DB_PORT
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_PORT
        - name: DB_NAME
          valueFrom:
            configMapKeyRef:
              name: user-crud-api-config
              key: DB_NAME
        - name: DB_USER
          valueFrom:
            secretKeyRef:
              name: user-crud-api-secret
              key: DB_USER
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: user-crud-api-secret
              key: DB_PASSWORD
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
        resources:
          limits:
            cpu: 500m
            memory: 512Mi
          requests:
            cpu: 250m
            memory: 256Mi
EOF
```

### 6.5. Создайте Service

```bash
kubectl apply -f - <<EOF
apiVersion: v1
kind: Service
metadata:
  name: user-crud-api
spec:
  type: ClusterIP
  ports:
  - port: 80
    targetPort: 8000
    protocol: TCP
  selector:
    app: user-crud-api
EOF
```

### 6.6. Создайте Ingress

```bash
kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: user-crud-api
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  ingressClassName: nginx
  rules:
  - host: arch.homework
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: user-crud-api
            port:
              number: 80
EOF
```

## Шаг 7: Проверка работоспособности

### Проверка через curl

```bash
# Health check
curl http://arch.homework/health

# Получить всех пользователей
curl http://arch.homework/users

# Создать пользователя
curl -X POST http://arch.homework/users \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "first_name": "Test",
    "last_name": "User"
  }'

# Получить пользователя по ID
curl http://arch.homework/users/1

# Обновить пользователя
curl -X PUT http://arch.homework/users/1 \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Updated",
    "last_name": "Name"
  }'

# Удалить пользователя
curl -X DELETE http://arch.homework/users/1
```

### Проверка через Postman

1. Импортируйте файл `User_CRUD_API.postman_collection.json` в Postman
2. Убедитесь, что переменная `baseUrl` установлена в `http://arch.homework`
3. Выполните запросы в следующем порядке:
    - Health Check
    - Create User
    - Get All Users
    - Get User by ID
    - Update User
    - Delete User

## Управление приложением

### Просмотр логов

```bash
# Логи приложения
kubectl logs -l app.kubernetes.io/name=user-crud-api -f

# Логи PostgreSQL
kubectl logs -l app.kubernetes.io/name=postgresql -f

# Логи Job миграции
kubectl logs job/user-crud-api-migration
```

### Масштабирование

```bash
kubectl scale deployment user-crud-api --replicas=3
```

### Обновление приложения

```bash
helm upgrade user-crud-api ./helm/user-crud-api --namespace default
```

### Удаление приложения

```bash
# Удаление приложения
helm uninstall user-crud-api

# Удаление PostgreSQL
helm uninstall postgres

# Удаление всех ресурсов
kubectl delete all,configmap,secret,ingress,job -l app.kubernetes.io/name=user-crud-api
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Информация о API |
| GET | `/health` | Health check |
| GET | `/users` | Получить всех пользователей |
| GET | `/users/{id}` | Получить пользователя по ID |
| POST | `/users` | Создать нового пользователя |
| PUT | `/users/{id}` | Обновить пользователя |
| DELETE | `/users/{id}` | Удалить пользователя |

## Структура данных User

```json
{
  "id": 1,
  "username": "johndoe",
  "email": "john.doe@example.com",
  "first_name": "John",
  "last_name": "Doe"
}
```

## Troubleshooting

### Проблема: Pod не запускается

```bash
kubectl describe pod <pod-name>
kubectl logs <pod-name>
```

### Проблема: Не работает Ingress

```bash
kubectl get ingress
kubectl describe ingress user-crud-api
```

Проверьте, что Nginx Ingress Controller запущен:
```bash
kubectl get pods -n ingress-nginx
```

### Проблема: Не удается подключиться к БД

```bash
# Проверьте, что PostgreSQL запущен
kubectl get pods | grep postgres

# Проверьте логи
kubectl logs -l app.kubernetes.io/name=postgresql

# Проверьте Secret и ConfigMap
kubectl get secret user-crud-api-secret -o yaml
kubectl get configmap user-crud-api-config -o yaml
```

### Проблема: Job миграции не выполнился

```bash
kubectl get jobs
kubectl describe job user-crud-api-migration
kubectl logs job/user-crud-api-migration
```

## Полезные команды

```bash
# Проверить все ресурсы
kubectl get all

# Получить информацию о сервисах
kubectl get svc

# Проверить Ingress
kubectl get ingress

# Подключиться к БД напрямую
kubectl run psql-client --rm -it --restart=Never \
  --image=postgres:15-alpine \
  --env="PGPASSWORD=userpass123" \
  -- psql -h postgres-postgresql -U userapp -d userdb

# Форвард порта для прямого доступа
kubectl port-forward svc/user-crud-api 8080:80
```



## Контакты и поддержка

При возникновении проблем проверьте:
1. Логи приложения
2. Логи PostgreSQL
3. Статус всех подов
4. Правильность конфигурации в ConfigMap и Secret