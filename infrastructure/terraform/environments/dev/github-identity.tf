locals {
  github_publisher_work_branches = {
    auth         = "work/github-actions-image-promotion"
    notification = "work/github-actions-image-promotion"
    frontend     = "work/frontend-argocd-deployment"
  }
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}



resource "aws_iam_role" "github_publisher" {
  for_each = local.github_publisher_work_branches

  name = "${local.name_prefix}-github-${each.key}-publisher"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      for subject in [
        var.github_oidc_subject,
        replace(
          var.github_oidc_subject,
          ":ref:refs/heads/main",
          ":ref:refs/heads/${each.value}"
        )
        ] : {
        Effect = "Allow"

        Principal = {
          Federated = aws_iam_openid_connect_provider.github.arn
        }

        Action = "sts:AssumeRoleWithWebIdentity"

        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
            "token.actions.githubusercontent.com:sub" = subject
          }
        }
      }
    ]
  })
}



resource "aws_iam_role_policy" "github_publisher" {
  for_each = toset(["auth", "notification"])

  name = "${each.key}-ecr-publisher"
  role = aws_iam_role.github_publisher[each.key].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect   = "Allow"
        Action   = "ecr:GetAuthorizationToken"
        Resource = "*"
      },
      {
        Effect = "Allow"

        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
          "ecr:DescribeImages",
          "ecr:DescribeImageScanFindings"
        ]

        Resource = module.ecr.repositories[each.key].arn
      }
    ]
  })
}

resource "aws_iam_role_policy" "frontend_publisher" {
  name = "frontend-publisher"
  role = aws_iam_role.github_publisher["frontend"].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = concat(
      [
        {
          Sid    = "ListFrontendBucket"
          Effect = "Allow"

          Action = [
            "s3:ListBucket",
            "s3:GetBucketLocation"
          ]

          Resource = module.frontend.bucket_arn
        },
        {
          Sid    = "ManageFrontendObjects"
          Effect = "Allow"

          Action = [
            "s3:GetObject",
            "s3:PutObject",
            "s3:DeleteObject"
          ]

          Resource = "${module.frontend.bucket_arn}/*"
        }
      ],
      [
        {
          Sid    = "InvalidateFrontendCache"
          Effect = "Allow"

          Action = [
            "cloudfront:CreateInvalidation",
            "cloudfront:GetInvalidation"
          ]

          Resource = module.frontend.distribution_arn
        }
      ]
    )
  })
}
