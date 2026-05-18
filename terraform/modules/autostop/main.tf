data "archive_file" "stop_scheduled" {
  type        = "zip"
  source_file = "${path.module}/lambda/stop_scheduled.py"
  output_path = "${path.module}/.build/stop_scheduled.zip"
}

data "archive_file" "stop_idle" {
  type        = "zip"
  source_file = "${path.module}/lambda/stop_idle.py"
  output_path = "${path.module}/.build/stop_idle.zip"
}

resource "aws_iam_role" "autostop_lambda" {
  name = "${var.name_prefix}-autostop-lambda"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "autostop_lambda" {
  name = "autostop-ec2"
  role = aws_iam_role.autostop_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances",
          "ec2:StopInstances",
          "cloudwatch:GetMetricStatistics",
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_lambda_function" "stop_scheduled" {
  filename         = data.archive_file.stop_scheduled.output_path
  function_name    = "${var.name_prefix}-autostop-scheduled"
  role             = aws_iam_role.autostop_lambda.arn
  handler          = "stop_scheduled.handler"
  runtime          = "python3.12"
  timeout          = 60
  source_code_hash = data.archive_file.stop_scheduled.output_base64sha256

  environment {
    variables = {
      TAG_KEY   = var.tag_key
      TAG_VALUE = var.tag_value
    }
  }
}

resource "aws_lambda_function" "stop_idle" {
  filename         = data.archive_file.stop_idle.output_path
  function_name    = "${var.name_prefix}-autostop-idle"
  role             = aws_iam_role.autostop_lambda.arn
  handler          = "stop_idle.handler"
  runtime          = "python3.12"
  timeout          = 120
  source_code_hash = data.archive_file.stop_idle.output_base64sha256

  environment {
    variables = {
      TAG_KEY       = var.tag_key
      TAG_VALUE     = var.tag_value
      CPU_THRESHOLD = tostring(var.idle_cpu_threshold)
      IDLE_HOURS    = tostring(var.idle_hours)
    }
  }
}

resource "aws_cloudwatch_event_rule" "nightly_stop" {
  name                = "${var.name_prefix}-devbox-nightly-stop"
  description         = "Stop devboxes tagged for auto-stop at end of day"
  schedule_expression = var.nightly_cron
}

resource "aws_cloudwatch_event_target" "nightly_stop" {
  rule      = aws_cloudwatch_event_rule.nightly_stop.name
  target_id = "stop-scheduled"
  arn       = aws_lambda_function.stop_scheduled.arn
}

resource "aws_lambda_permission" "nightly_stop" {
  statement_id  = "AllowEventBridgeNightly"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.stop_scheduled.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.nightly_stop.arn
}

resource "aws_cloudwatch_event_rule" "idle_check" {
  name                = "${var.name_prefix}-devbox-idle-check"
  description         = "Check for idle devboxes every 15 minutes"
  schedule_expression = "rate(15 minutes)"
}

resource "aws_cloudwatch_event_target" "idle_check" {
  rule      = aws_cloudwatch_event_rule.idle_check.name
  target_id = "stop-idle"
  arn       = aws_lambda_function.stop_idle.arn
}

resource "aws_lambda_permission" "idle_check" {
  statement_id  = "AllowEventBridgeIdle"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.stop_idle.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.idle_check.arn
}
