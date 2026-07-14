output "alb_dns_name" {
  description = "Public DNS of the API load balancer"
  value       = aws_lb.main.dns_name
}

output "ecr_repository_url" {
  description = "Push API images here"
  value       = aws_ecr_repository.api.repository_url
}

output "rds_address" {
  description = "PostgreSQL endpoint"
  value       = aws_db_instance.main.address
}

output "redis_address" {
  description = "ElastiCache endpoint"
  value       = aws_elasticache_cluster.main.cache_nodes[0].address
}
