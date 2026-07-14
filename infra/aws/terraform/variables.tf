variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Project name used as a resource prefix"
  type        = string
  default     = "app-starter"
}

variable "vpc_cidr" {
  description = "VPC CIDR block"
  type        = string
  default     = "10.0.0.0/16"
}

variable "db_username" {
  description = "RDS master username"
  type        = string
  default     = "app"
}

variable "db_password" {
  description = "RDS master password — supply via tfvars/SSM, never commit"
  type        = string
  sensitive   = true
}

variable "api_image_tag" {
  description = "Container image tag to deploy"
  type        = string
  default     = "latest"
}

variable "api_desired_count" {
  description = "Number of API tasks"
  type        = number
  default     = 2
}
