output "vpc_id" {
  value = module.network.vpc_id
}

output "public_subnet_ids" {
  value = module.network.public_subnet_ids
}

output "private_eks_subnet_ids" {
  value = module.network.private_eks_subnet_ids
}

output "private_rds_subnet_ids" {
  value = module.network.private_rds_subnet_ids
}

output "nat_gateway_id" {
  value = module.network.nat_gateway_id
}


output "cluster_name" {
  value = module.eks_control_plane.cluster_name
}

output "cluster_security_group_id" {
  value = module.eks_control_plane.cluster_security_group_id
}

output "eks_administrator_role_arn" {
  value = module.eks_iam.administrator_role_arn
}

output "node_group_name" {
  value = module.eks_compute.node_group_name
}

output "oidc_provider_arn" {
  value = module.eks_compute.oidc_provider_arn
}


output "ecr_repositories" {
  value = module.ecr.repositories
}

output "database" {
  value = module.rds.database
}

output "rds_master_secret_arn" {
  value     = module.rds.master_secret_arn
  sensitive = true
}

output "welcome_email_queue_url" {
  value = module.sqs.welcome_email_queue_url
}

output "welcome_email_queue_arn" {
  value = module.sqs.welcome_email_queue_arn
}

output "welcome_email_dlq_arn" {
  value = module.sqs.dlq_arn
}


output "workload_role_arns" {
  value = {
    for name, role in aws_iam_role.workload :
    name => role.arn
  }
}

output "github_publisher_role_arns" {
  value = {
    for name, role in aws_iam_role.github_publisher :
    name => role.arn
  }
}

output "auth_secret_arn" {
  value = aws_secretsmanager_secret.auth.arn
}

output "alb_controller_role_arn" {
  value = module.aws_load_balancer_controller.role_arn
}

output "github_oidc_provider_arn" {
  value = aws_iam_openid_connect_provider.github.arn
}

output "frontend_certificate_arn" {
  value = module.frontend_certificate.certificate_arn
}

output "api_certificate_arn" {
  value = module.api_certificate.certificate_arn
}

output "frontend_certificate_validation" {
  value = module.frontend_certificate.validation_records
}

output "api_certificate_validation" {
  value = module.api_certificate.validation_records
}

output "frontend_bucket_name" {
  value = module.frontend.bucket_name
}

output "frontend_distribution_id" {
  value = module.frontend.distribution_id
}

output "frontend_distribution_domain_name" {
  value = module.frontend.distribution_domain_name
}

output "frontend_url" {
  value = "https://${var.frontend_domain_name}"
}
