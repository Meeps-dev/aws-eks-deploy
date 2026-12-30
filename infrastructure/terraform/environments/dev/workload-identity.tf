locals {
  workload_service_accounts = {
    auth             = "auth-sa"
    notification     = "notification-sa"
    "auth-bootstrap" = "auth-bootstrap-sa"
  }

  workload_policies = {
    auth = jsonencode({
      Version = "2012-10-17"

      Statement = [
        {
          Effect   = "Allow"
          Action   = ["sqs:SendMessage"]
          Resource = module.sqs.welcome_email_queue_arn
        },
        {
          Effect = "Allow"
          Action = [
            "secretsmanager:GetSecretValue",
            "secretsmanager:DescribeSecret"
          ]
          Resource = aws_secretsmanager_secret.auth.arn
        }
      ]
    })

    notification = jsonencode({
      Version = "2012-10-17"

      Statement = [
        {
          Effect = "Allow"
          Action = [
            "sqs:ReceiveMessage",
            "sqs:DeleteMessage",
            "sqs:GetQueueAttributes"
          ]
          Resource = module.sqs.welcome_email_queue_arn
        },
        {
          Effect = "Allow"
          Action = ["ses:SendEmail"]

          Resource = concat(
            [
              "arn:aws:ses:${var.aws_region}:${var.expected_aws_account_id}:identity/${var.ses_identity_name}"
            ],
            [
              for identity in var.ses_sandbox_recipient_identities :
              "arn:aws:ses:${var.aws_region}:${var.expected_aws_account_id}:identity/${identity}"
            ]
          )

          Condition = {
            StringEquals = {
              "ses:FromAddress" = "hello@meepschat.live"
            }
          }
        }
      ]
    })

    "auth-bootstrap" = jsonencode({
      Version = "2012-10-17"

      Statement = [{
        Effect = "Allow"

        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]

        Resource = [
          aws_secretsmanager_secret.auth.arn,
          module.rds.master_secret_arn
        ]
      }]
    })
  }
}

resource "aws_iam_role" "workload" {
  for_each = local.workload_service_accounts

  name = "${local.name_prefix}-${each.key}-pod-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Effect = "Allow"

      Principal = {
        Service = "pods.eks.amazonaws.com"
      }

      Action = [
        "sts:AssumeRole",
        "sts:TagSession"
      ]

      Condition = {
        StringEquals = {
          "aws:RequestTag/eks-cluster-arn"            = module.eks_control_plane.cluster_arn
          "aws:RequestTag/kubernetes-namespace"       = "meeps-dev"
          "aws:RequestTag/kubernetes-service-account" = each.value
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "workload" {
  for_each = local.workload_service_accounts

  name   = "${each.key}-permissions"
  role   = aws_iam_role.workload[each.key].id
  policy = local.workload_policies[each.key]
}

resource "aws_eks_pod_identity_association" "workload" {
  for_each = local.workload_service_accounts

  cluster_name    = module.eks_control_plane.cluster_name
  namespace       = "meeps-dev"
  service_account = each.value
  role_arn        = aws_iam_role.workload[each.key].arn

  depends_on = [aws_iam_role_policy.workload]
}
