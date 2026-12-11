output "environment_url" {
  value = "http://${aws_elastic_beanstalk_environment.backend.cname}"
}

output "eb_application_name" {
  value = aws_elastic_beanstalk_application.backend.name
}

output "eb_environment_name" {
  value = aws_elastic_beanstalk_environment.backend.name
}

output "app_deploy_role_arn" {
  value = aws_iam_role.app_deploy.arn
}

output "infra_deploy_role_arn" {
  value = aws_iam_role.infra_deploy.arn
}

output "db_endpoint" {
  value = aws_db_instance.postgres.address
}
