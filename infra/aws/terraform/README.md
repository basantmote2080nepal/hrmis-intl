# AWS Terraform — INERT REFERENCE

**This is the optional upgrade path, NOT the default deploy.** The default is
Render (`render.yaml` at the repo root). Nothing here runs in CI; there is no
state backend; `terraform apply` has never been executed.

What it sketches: VPC (2 AZ, public/private subnets, single NAT), ECS Fargate
(api + celery worker services), RDS PostgreSQL 16, ElastiCache Redis, ALB with
health checks on `/healthz`, ECR repository.

When Render's ceiling hurts:

```bash
cd infra/aws/terraform
terraform init          # add a state backend first (S3 + DynamoDB lock)
terraform plan -var-file=your.tfvars
```

Before real use: add a state backend, pin AMIs/versions to your standards,
review sizing (everything here is minimum-viable), add S3+CloudFront for the
web static site, and wire secrets through SSM/Secrets Manager instead of
plain variables.

Backups: RDS automated backups are enabled (`backup_retention_period = 7` in
rds.tf) and `skip_final_snapshot = true` is a dev convenience — flip it before
production. For point-in-time recovery beyond RDS defaults or cross-region
copies, layer AWS Backup or pgBackRest onto this sketch.
