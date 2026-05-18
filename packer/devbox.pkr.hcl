packer {
  required_version = ">= 1.9.0"
  required_plugins {
    amazon = {
      version = ">= 1.2.0"
      source  = "github.com/hashicorp/amazon"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "us-west-2"
}

variable "instance_type" {
  type    = string
  default = "t3.large"
}

variable "ami_version" {
  type    = string
  default = "v1"
}

locals {
  timestamp = formatdate("YYYY-MM-DD-hhmm", timestamp())
  ami_name  = "devbox-golden-${var.ami_version}-${local.timestamp}"
}

source "amazon-ebs" "devbox" {
  ami_name      = local.ami_name
  instance_type = var.instance_type
  region        = var.aws_region

  source_ami_filter {
    filters = {
      name                = "al2023-ami-*-x86_64"
      root-device-type    = "ebs"
      virtualization-type = "hvm"
    }
    owners      = ["amazon"]
    most_recent = true
  }

  ssh_username = "ec2-user"
  tags = {
    Name        = local.ami_name
    DevboxRole  = "golden-ami"
    DevboxVersion = var.ami_version
    BuiltAt     = local.timestamp
  }
}

build {
  name    = "devbox-golden"
  sources = ["source.amazon-ebs.devbox"]

  provisioner "shell" {
    script = "${path.root}/../scripts/packer-provision.sh"
  }

  provisioner "shell" {
    inline = [
      "sudo mkdir -p /opt/devbox",
      "sudo cp /tmp/bootstrap.sh /opt/devbox/bootstrap.sh 2>/dev/null || true",
    ]
  }

  provisioner "file" {
    source      = "${path.root}/../scripts/bootstrap.sh"
    destination = "/tmp/bootstrap.sh"
  }

  provisioner "shell" {
    inline = [
      "sudo mv /tmp/bootstrap.sh /opt/devbox/bootstrap.sh",
      "sudo chmod +x /opt/devbox/bootstrap.sh /opt/devbox/configure-devbox.sh 2>/dev/null || true",
    ]
  }

  provisioner "file" {
    source      = "${path.root}/../scripts/configure-devbox.sh"
    destination = "/tmp/configure-devbox.sh"
  }

  provisioner "shell" {
    inline = [
      "sudo mv /tmp/configure-devbox.sh /opt/devbox/configure-devbox.sh",
      "sudo chmod +x /opt/devbox/configure-devbox.sh",
    ]
  }

  post-processor "manifest" {
    output     = "${path.root}/manifest.json"
    strip_path = true
  }
}
