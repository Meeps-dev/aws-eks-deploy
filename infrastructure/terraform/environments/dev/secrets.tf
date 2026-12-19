resource "aws_secretsmanager_secret" "auth" {
  name                    = "meeps/gitops/dev/auth"
  description             = "SocialApp Auth application configuration"
  recovery_window_in_days = 7
}
