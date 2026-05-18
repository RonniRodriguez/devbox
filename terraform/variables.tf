variable "aws_region" {
  description = "AWS region for Devbox resources"
  type        = string
  default     = "us-west-2"
}

variable "environment" {
  description = "Environment name (dev, staging)"
  type        = string
  default     = "dev"
}

variable "instance_type" {
  description = "EC2 instance type for dev boxes"
  type        = string
  default     = "t3.micro"
}

variable "root_volume_size_gb" {
  description = "Root EBS volume size in GB"
  type        = number
  default     = 100
}

variable "allowed_ssh_cidr_blocks" {
  description = "CIDR blocks allowed to SSH into dev boxes"
  type        = list(string)
  default     = ["0.0.0.0/0"] # Restrict in production
}

variable "enable_ssm" {
  description = "Enable SSM Session Manager (recommended over SSH)"
  type        = bool
  default     = true
}

variable "devbox_ami_id" {
  description = "Optional custom AMI. Leave empty to use latest Amazon Linux 2023"
  type        = string
  default     = ""
}

variable "engineer_name" {
  description = "Engineer identifier for tagging (set per devbox via CLI)"
  type        = string
  default     = ""
}

variable "devbox_id" {
  description = "Unique devbox instance ID (set by CLI on create)"
  type        = string
  default     = ""
}

variable "public_key" {
  description = "SSH public key for ec2-user access"
  type        = string
}

variable "use_golden_ami" {
  description = "Launch from Packer-built golden AMI (faster boot)"
  type        = bool
  default     = false
}

variable "enable_auto_stop" {
  description = "Tag instance for nightly + idle auto-stop Lambdas"
  type        = bool
  default     = false
}
