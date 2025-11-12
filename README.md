# Домашнее задание 4: Helm & User CRUD API
### Инструкция по установке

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

## Шаг 1: Проверка окружения

### Установка Nginx Ingress Controller

Использован из ДЗ№3

### Добавление записи в /etc/hosts

из ДЗ№3

Для Minikube также выполните:
```bash
minikube tunnel
```

## Шаг 2: Сборка Docker образа

```bash
cd app/
docker build --platform linux/amd64  -t user-crud-api:1.0.0 .
```


Для registry:
```bash
docker tag user-crud-api:1.0.0 shibanovvv1/user-crud-api:1.0.0
docker push shibanovvv1/user-crud-api:1.0.0
```

## Шаг 3: Установка PostgreSQL

Установите PostgreSQL с файлом конфигурации:

```bash
hhelm install postgres oci://registry-1.docker.io/bitnamicharts/postgresql -f postgres-values.yaml --namespace default
```

Проверьте статус установки:

```bash
kubectl get pods 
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


## Проверка работоспособности

### Проверка через curl

```bash
# Health check
curl http://arch.homework/users/health

# Получить всех пользователей
curl http://arch.homework/users/users

# Создать пользователя
curl -X POST http://arch.homework/users/users \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "email": "test@example.com",
    "first_name": "Test",
    "last_name": "User"
  }'

# Получить пользователя по ID
curl http://arch.homework/users/users/1

# Обновить пользователя
curl -X PUT http://arch.homework/users/users/1 \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Updated",
    "last_name": "Name"
  }'

# Удалить пользователя
curl -X DELETE http://arch.homework/users/users/1
```

### Проверка через коллекцию Postman

```bash
newman run User_CRUD_API.postman_collection.json
```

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

| Method | Endpoint (начиная с `/users`) | Description |
|--------|-------------------------------|-------------|
| GET | `/`                           | Информация о API |
| GET | `/health`                     | Health check |
| GET | `/users`                      | Получить всех пользователей |
| GET | `/users/{id}`                 | Получить пользователя по ID |
| POST | `/users`                      | Создать нового пользователя |
| PUT | `/users/{id}`                 | Обновить пользователя |
| DELETE | `/users/{id}`                 | Удалить пользователя |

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
kubectl get svc -n m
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