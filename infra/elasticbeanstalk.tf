data "aws_elastic_beanstalk_solution_stack" "docker" {
  most_recent = true
  name_regex  = "^64bit Amazon Linux 2023 .* running Docker$"
}

resource "aws_elastic_beanstalk_application" "backend" {
  name = var.project_name
}

resource "random_password" "django_secret" {
  length  = 50
  special = true
}

locals {
  # cname_prefix below fixes this domain ahead of time, so ALLOWED_HOSTS
  # doesn't depend on a value only known after the environment exists.
  eb_domain     = "${var.project_name}.${var.aws_region}.elasticbeanstalk.com"
  allowed_hosts = join(",", concat(["localhost", "127.0.0.1", local.eb_domain], var.extra_allowed_hosts))
}

resource "aws_elastic_beanstalk_environment" "backend" {
  name                = "${var.project_name}-env"
  application         = aws_elastic_beanstalk_application.backend.name
  solution_stack_name = data.aws_elastic_beanstalk_solution_stack.docker.name
  cname_prefix        = var.project_name

  setting {
    namespace = "aws:autoscaling:launchconfiguration"
    name      = "IamInstanceProfile"
    value     = aws_iam_instance_profile.eb_instance.name
  }
  setting {
    namespace = "aws:autoscaling:launchconfiguration"
    name      = "InstanceType"
    value     = "t3.micro"
  }
  setting {
    namespace = "aws:autoscaling:launchconfiguration"
    name      = "SecurityGroups"
    value     = aws_security_group.app.id
  }
  setting {
    namespace = "aws:elasticbeanstalk:environment"
    name      = "ServiceRole"
    value     = aws_iam_role.eb_service.name
  }
  setting {
    namespace = "aws:elasticbeanstalk:environment"
    name      = "EnvironmentType"
    value     = "SingleInstance" # no load balancer: smallest/cheapest setup for this project's size
  }

  dynamic "setting" {
    for_each = {
      SECRET_KEY           = random_password.django_secret.result
      DEBUG                = "False"
      ALLOWED_HOSTS        = local.allowed_hosts
      DB_NAME              = var.db_name
      DB_USER              = var.db_username
      DB_PASSWORD          = random_password.db.result
      DB_HOST              = aws_db_instance.postgres.address
      DB_PORT              = "5432"
      CORS_ALLOWED_ORIGINS = var.frontend_url
      EMAIL_BACKEND        = "django.core.mail.backends.console.EmailBackend"
    }
    content {
      namespace = "aws:elasticbeanstalk:application:environment"
      name      = setting.key
      value     = setting.value
    }
  }
}
