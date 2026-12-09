# socialapp architecture

The app has a static frontend, two FastAPI services, and one PostgreSQL
database.

## Component layout

```text
+----------------------+  GET pages/config  +------------------------+
| Browser              |------------------->| Frontend (Nginx)       |
| Signup, login,       |                    | localhost:5500 -> :80  |
| welcome, session JWT |                    +------------------------+
+----------+-----------+
           |
           | /api/v1/auth/* via localhost:8001 (CORS)
           v
+----------------------------+  SQL  +-----------------------+
| Auth API (auth:8001)       |------>| PostgreSQL (db:5432)  |
| Routes -> bcrypt + JWT     |       | users, pgdata volume  |
|        -> SQLAlchemy       |       +-----------------------+
|        -> notification HTTP|
+------------+---------------+
             |
             | POST /api/v1/notifications/welcome
             v
+-------------------------------+
| Notification API              |
| notification:8002             |
| Route -> HTML + text template |
|       -> sender factory       |
+----------------+--------------+
                 |
                 +-- console --> [Container log]
                 |
                 +-- ses ------> [Amazon SES v2] --> [Recipient inbox]
```

- **Frontend** serves the HTML and JavaScript. The browser calls Auth
  directly and keeps the JWT in `sessionStorage`.
- **Auth** owns the user database and handles signup, login, and JWT
  validation.
- **Notification** builds welcome emails and sends them through the
  configured sender. It is stateless.
- **Compose** publishes the web and API ports on loopback. Services call
  each other using their Compose service names.

## Request flows

### Signup

```text
[Browser submits signup form]
              |
              | POST /api/v1/auth/signup
              v
+----------------------------+
| Auth validates the payload |--- invalid -------> [422 / form error]
+-------------+--------------+
              | valid
              v
+----------------------------+
| Check email and username   |--- already taken --> [409 / form error]
| in PostgreSQL              |
+-------------+--------------+
              | available
              v
[Hash password with bcrypt and commit user to PostgreSQL]
              |
              v
[Sign JWT and send 201 { user, token }]
              |
              +----> [Browser stores JWT + user in sessionStorage]
              |                     |
              |                     v
              |        [Open welcome.html and call GET /me]
              |
              +----> [Auth starts welcome email background task]
```

### Welcome email

```text
[Auth background task, after the signup response]
              |
              | POST /api/v1/notifications/welcome
              v
[Notification builds HTML and plain-text bodies]
              |
              +-- console --> [Log message] --> [202 to Auth]
              |
              +-- ses ------> [Call Amazon SES v2 SendEmail]
                                         |
                                         +-- accepted --> [202 + message ID]
                                         |                     |
                                         |                     v
                                         |                [SES delivery]
                                         |
                                         +-- failed ----> [502 to Auth]
                                                              |
                                                              v
                                                      [Auth logs failure]
```

- **Signup and email run separately.** Auth starts the email request after
  sending the signup response. A Notification failure leaves the account
  intact.
- **Email is best effort.** The background task runs in the Auth process
  without a durable queue. A process restart or interrupted request can
  lose the welcome email.
- **SES acceptance comes first.** A message ID records acceptance. Inbox
  delivery happens afterward.

### Login and current user

```text
[Browser submits email or username + password]
              |
              | POST /api/v1/auth/login
              v
[Auth finds the account in PostgreSQL and checks bcrypt]
              |
              +-- invalid credentials ------> [401 / form error]
              +-- valid, account disabled --> [403 / form error]
              +-- valid, account active ----> [200 { user, token }]
                                                       |
                                                       v
                                    [Browser stores JWT and opens welcome]

[Welcome page] -- GET /api/v1/auth/me + Bearer JWT --> [Auth]
                   |                                  |
                   |                                  +-- invalid JWT
                   |                                  |   or unknown user -> [401]
                   |                                  |
                   |                                  +-- disabled user ---> [403]
                   |                                  |
                   |                                  +-- active user -----> [200]
                   v
[200 refreshes user data; 401 clears session and returns to signup]
```

## EKS deployment layout

```text
[Browser]
    |
    +-- HTTPS meepschat.live / www.meepschat.live
    |         |
    |         v
    |   [CloudFront] --> [Private S3 bucket with frontend files]
    |
    +-- HTTPS api.meepschat.live
              |
              v
        [Public Application Load Balancer]
              | Ingress rule for api.meepschat.live
              v
        [EKS: auth Service selects Auth Pods on :8001]
              |
              +-- PostgreSQL/TLS --> [Private RDS PostgreSQL]
              |
              +-- Internal HTTP --> [EKS: notification ClusterIP :8002]
                                               |
                                               v
                                    [EKS: Notification Pods]
                                               |
                                               +-- HTTPS --> [Amazon SES v2]
```

### Deployment order

#### 1. Cluster, network, and database

- Use an EKS cluster with Linux EC2 managed nodes in private subnets. Put RDS
  in private subnets and the internet-facing Application Load Balancer (ALB)
  in public subnets across at least two Availability Zones.
- Allow the ALB to reach Auth Pods on `8001` and Auth to reach RDS on
  `5432`. Allow Auth to call Notification on `8002` within the cluster.
- Give the nodes and workloads outbound access to the AWS APIs they use,
  including ECR, EKS Auth for Pod Identity, Secrets Manager, and SES.
- Install the EKS Pod Identity Agent on the cluster for workload IAM.
  [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)

#### 2. Images, Kubernetes services, and ingress

- Build the `auth` and `notification` Dockerfile targets for the EKS node
  CPU architecture. Push both images to ECR.
- Run the containers as separate Deployments in the same namespace, for
  example `socialapp`. Create a ClusterIP Service named `auth` on port
  `8001` and another named `notification` on port `8002`.
- Set Auth's `NOTIFICATION_SERVICE_URL=http://notification:8002`. Kubernetes
  resolves the short name within the shared namespace. Keep Notification
  accessible through its internal Service.
  [Kubernetes Service DNS](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- Install the AWS Load Balancer Controller with its own IAM permissions.
  Create an Ingress with class `alb` and route `api.meepschat.live` to the
  `auth` Service on `8001`. Set the ALB scheme to `internet-facing`, the
  target type to `ip`, and the health check path to `/health/ready`.
  [ALB Ingress on EKS](https://docs.aws.amazon.com/eks/latest/userguide/alb-ingress.html),
  [Ingress annotations](https://kubernetes-sigs.github.io/aws-load-balancer-controller/latest/guide/ingress/annotations/)
- Use `/health` for both Deployments' liveness probes. Use `/health/ready`
  for Auth readiness and `/health` for Notification readiness.

#### 3. Runtime configuration

- Use ConfigMaps for non-secret environment values. Set
  `ENVIRONMENT=production` and `DEBUG=false` on both Deployments and set
  Auth's `CORS_ORIGINS` to `["https://meepschat.live","https://www.meepschat.live"]`.
- Store Auth's generated `JWT_SECRET` and RDS `DATABASE_URL` in Secrets
  Manager. Use the AWS provider for Secrets Store CSI Driver with secret sync
  enabled. Mount the Auth secret through a `SecretProviderClass` and use
  `secretKeyRef` to read the synced Kubernetes Secret as environment
  variables. Give Auth's ServiceAccount access to that Secrets Manager
  secret through its own Pod Identity association.
  [Secrets Manager on EKS](https://docs.aws.amazon.com/secretsmanager/latest/userguide/integrate_eks.html),
  [CSI secret sync](https://secrets-store-csi-driver.sigs.k8s.io/topics/sync-as-kubernetes-secret)
- Use the `postgresql+asyncpg://` scheme and require TLS. Start one Auth
  replica to create the schema on a fresh database before scaling. Add
  migrations before changing the schema of a live database.

#### 4. Amazon SES

- Set Notification's `EMAIL_PROVIDER=ses`, `AWS_REGION`, verified
  `EMAIL_FROM`, and `APP_URL=https://meepschat.live`.
- Associate Notification's dedicated Kubernetes ServiceAccount with an IAM
  role that grants `ses:SendEmail` on the SES identity. Set the Deployment's
  `serviceAccountName` to that ServiceAccount so Boto3 can use the Pod's
  temporary credentials.
  [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- Request SES production access in that region to send to unverified
  recipients. [SES sandbox and production access](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html)

#### 5. Frontend and HTTPS

- Upload the contents of `frontend/` to a private S3 bucket.
- Configure CloudFront with origin access control, `index.html` as the
  default root object, and the apex and `www` domains as alternate names.
- Create the CloudFront ACM certificate in `us-east-1`. Create the
  `api.meepschat.live` certificate in the ALB's region.
- Configure an HTTPS listener for the Auth Ingress and attach the API
  certificate using the Ingress certificate ARN annotation.
- Add the certificate validation records at your DNS provider.
  [CloudFront certificate requirements](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html)

#### 6. DNS and verification

You can keep the current registrar and add SES and certificate validation
records before the app is deployed.

| Domain | Target |
|---|---|
| `meepschat.live` | CloudFront |
| `www.meepschat.live` | CloudFront |
| `api.meepschat.live` | Application Load Balancer |

- Use alias records in Route 53. With another DNS provider, use its apex
  alias or flattening feature for the root domain.
  [Route 53 to CloudFront](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html),
  [Route 53 to an ALB](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-elb-load-balancer.html)
- Once DNS and HTTPS are working, open the site and check the API's
  `/health/ready` endpoint. Then test signup, login, and email delivery.

