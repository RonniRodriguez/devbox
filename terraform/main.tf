data "aws_caller_identity" "current" {}

data "aws_ami" "amazon_linux" {
  count       = var.devbox_ami_id == "" && !var.use_golden_ami ? 1 : 0
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

data "aws_ami" "golden" {
  count       = var.devbox_ami_id == "" && var.use_golden_ami ? 1 : 0
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "name"
    values = ["devbox-golden-*"]
  }

  filter {
    name   = "tag:DevboxRole"
    values = ["golden-ami"]
  }
}

locals {
  ami_id = (
    var.devbox_ami_id != "" ? var.devbox_ami_id :
    var.use_golden_ami ? data.aws_ami.golden[0].id :
    data.aws_ami.amazon_linux[0].id
  )
  name            = var.devbox_id != "" ? "devbox-${var.devbox_id}" : "devbox-shared"
  use_golden      = var.use_golden_ami || var.devbox_ami_id != ""
  user_data_script = local.use_golden ? "configure-devbox.sh" : "bootstrap.sh"
}

resource "aws_key_pair" "devbox" {
  key_name   = "${local.name}-key"
  public_key = var.public_key
}

resource "aws_instance" "devbox" {
  ami                    = local.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.devbox.id]
  iam_instance_profile   = aws_iam_instance_profile.devbox.name
  key_name               = aws_key_pair.devbox.key_name

  user_data = templatefile("${path.module}/../scripts/${local.user_data_script}", {
    engineer_name = var.engineer_name != "" ? var.engineer_name : "engineer"
    devbox_id     = var.devbox_id != "" ? var.devbox_id : "default"
  })

  root_block_device {
    volume_size           = var.root_volume_size_gb
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = false
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  tags = {
    Name           = local.name
    DevboxId       = var.devbox_id
    Engineer       = var.engineer_name
    DevboxRole     = "development-environment"
    DevboxAutoStop = var.enable_auto_stop ? "true" : "false"
    GoldenAmi      = local.use_golden ? "true" : "false"
  }

  lifecycle {
    ignore_changes = [ami]
  }
}

resource "aws_eip" "devbox" {
  domain = "vpc"

  tags = {
    Name     = "${local.name}-eip"
    DevboxId = var.devbox_id
  }
}

resource "aws_eip_association" "devbox" {
  instance_id   = aws_instance.devbox.id
  allocation_id = aws_eip.devbox.id
}

output "instance_id" {
  value = aws_instance.devbox.id
}

output "public_ip" {
  value = aws_eip.devbox.public_ip
}

output "private_ip" {
  value = aws_instance.devbox.private_ip
}

output "devbox_id" {
  value = var.devbox_id
}

output "ssm_connect_command" {
  value = "aws ssm start-session --target ${aws_instance.devbox.id}"
}

output "ssh_command" {
  value = "ssh -i ~/.devbox/devbox ec2-user@${aws_eip.devbox.public_ip}"
}
