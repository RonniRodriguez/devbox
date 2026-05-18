# Shared platform: auto-stop Lambdas + DynamoDB for control plane API.
# Deploy once: devbox platform deploy

module "autostop" {
  source = "../modules/autostop"

  name_prefix  = var.name_prefix
  nightly_cron = var.nightly_cron
}

resource "aws_dynamodb_table" "devboxes" {
  name         = "${var.name_prefix}-devboxes"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "devbox_id"

  attribute {
    name = "devbox_id"
    type = "S"
  }

  attribute {
    name = "engineer"
    type = "S"
  }

  global_secondary_index {
    name            = "engineer-index"
    hash_key        = "engineer"
    projection_type = "ALL"
  }

  tags = {
    Name = "${var.name_prefix}-devboxes"
  }
}

output "dynamodb_table_name" {
  value = aws_dynamodb_table.devboxes.name
}

output "autostop_scheduled_lambda" {
  value = module.autostop.scheduled_lambda_arn
}

output "autostop_nightly_rule" {
  value = module.autostop.nightly_rule_arn
}
