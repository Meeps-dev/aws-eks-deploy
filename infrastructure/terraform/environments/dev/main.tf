locals {
  name_prefix = "meeps-gitops-dev"
}

module "network" {
  source = "../../modules/network"

  name_prefix              = local.name_prefix
  vpc_cidr                 = var.vpc_cidr
  availability_zones       = var.availability_zones
  public_subnet_cidrs      = var.public_subnet_cidrs
  private_eks_subnet_cidrs = var.private_eks_subnet_cidrs
  private_rds_subnet_cidrs = var.private_rds_subnet_cidrs
}


locals {
  eks_cluster_name = "${local.name_prefix}-eks"
  eks_version      = "1.36"
}

module "eks_iam" {
  source = "../../modules/eks-iam"

  name_prefix                         = local.name_prefix
  aws_region                          = var.aws_region
  cluster_name                        = local.eks_cluster_name
  administrator_trusted_principal_arn = var.cluster_admin_trusted_principal_arn
}

module "eks_control_plane" {
  source = "../../modules/eks-control-plane"

  cluster_name                     = local.eks_cluster_name
  kubernetes_version               = local.eks_version
  cluster_support_type             = "STANDARD"
  cluster_role_arn                 = module.eks_iam.cluster_role_arn
  private_subnet_ids               = module.network.private_eks_subnet_ids
  public_access_cidrs              = var.cluster_endpoint_public_access_cidrs
  service_ipv4_cidr                = "172.20.0.0/16"
  administrator_role_arn           = module.eks_iam.administrator_role_arn
  control_plane_log_retention_days = 3

  depends_on = [module.eks_iam]
}

module "eks_compute" {
  source = "../../modules/eks-compute"

  name_prefix        = local.name_prefix
  cluster_name       = module.eks_control_plane.cluster_name
  kubernetes_version = local.eks_version
  oidc_issuer_url    = module.eks_control_plane.oidc_issuer_url
  node_role_arn      = module.eks_iam.node_role_arn
  private_subnet_ids = module.network.private_eks_subnet_ids

  node_instance_types   = ["t3.small"]
  node_ami_type         = "AL2023_x86_64_STANDARD"
  node_capacity_type    = "ON_DEMAND"
  node_desired_size     = 2
  node_min_size         = 2
  node_max_size         = 2
  node_root_volume_size = 20

  addon_versions = {
    vpc_cni                = "v1.23.3-eksbuild.2"
    coredns                = "v1.14.7-eksbuild.42"
    kube_proxy             = "v1.36.0-eksbuild.71"
    eks_pod_identity_agent = "v1.4.1-eksbuild.3"
  }

  node_labels = {
    environment = "dev"
    workload    = "general"
    capacity    = "on-demand"
  }

  resource_tags = {
    Project     = "meeps-gitops"
    Environment = "dev"
    Repository  = "aws-eks-deploy"
    ManagedBy   = "Terraform"
  }

  depends_on = [
    module.eks_iam
  ]
}


module "ecr" {
  source = "../../modules/ecr"

  repositories = {
    auth         = "${local.name_prefix}-auth"
    notification = "${local.name_prefix}-notification"
  }
}

module "rds" {
  source = "../../modules/rds"

  name_prefix                = local.name_prefix
  vpc_id                     = module.network.vpc_id
  private_subnet_ids         = module.network.private_rds_subnet_ids
  workload_security_group_id = module.eks_control_plane.cluster_security_group_id
  engine_version             = "16.16"
  instance_class             = "db.t4g.micro"
  database_name              = "social_auth"
  master_username            = "meeps_admin"
}

module "sqs" {
  source = "../../modules/sqs"

  queue_name = "${local.name_prefix}-welcome-email"
}


module "aws_load_balancer_controller" {
  source = "../../modules/aws-load-balancer-controller"

  name_prefix          = local.name_prefix
  oidc_provider_arn    = module.eks_compute.oidc_provider_arn
  oidc_issuer_url      = module.eks_control_plane.oidc_issuer_url
  namespace            = "kube-system"
  service_account_name = "aws-load-balancer-controller"
}

module "frontend_certificate" {
  source = "../../modules/acm-certificate"


  providers = {
    aws = aws.us_east_1
  }

  domain_name = var.frontend_domain_name
}

module "api_certificate" {
  source = "../../modules/acm-certificate"

  domain_name = var.api_domain_name
}

module "frontend" {
  source = "../../modules/frontend"

  name_prefix = local.name_prefix
  bucket_name = "${local.name_prefix}-frontend-${var.expected_aws_account_id}-${var.aws_region}"
  domain_name = var.frontend_domain_name

  certificate_arn = module.frontend_certificate.certificate_arn
}
