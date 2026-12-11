variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "docspace-backend"
}

variable "github_repository" {
  type        = string
  description = "GitHub \"owner/repo\" allowed to assume the deploy roles via OIDC"
}

variable "create_github_oidc_provider" {
  type        = bool
  default     = true
  description = "Set false if another stack (e.g. the frontend) already created the GitHub OIDC provider in this same AWS account"
}

variable "db_name" {
  type    = string
  default = "docspace"
}

variable "db_username" {
  type    = string
  default = "docspace"
}

variable "frontend_url" {
  type        = string
  description = "Frontend's public URL, for CORS_ALLOWED_ORIGINS (e.g. https://xxxx.us-east-1.awsapprunner.com)"
}

variable "extra_allowed_hosts" {
  type        = list(string)
  default     = []
  description = "Extra hostnames for Django's ALLOWED_HOSTS, beyond the EB environment's own domain"
}
