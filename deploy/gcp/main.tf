terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

provider "google" {
  project = "tracksync-516502"
  region  = "asia-northeast3"
  zone    = "asia-northeast3-a"
}

locals {
  # Keep the existing production state and names. Unknown workspaces fail closed.
  environment = { default = "production", test = "test" }[terraform.workspace]
  testing     = local.environment == "test"
  # Match the measured PANNs test VM. Keep the scheduled production VM small.
  machine_type     = local.testing ? "e2-custom-4-8192" : "e2-micro"
  schedule_enabled = !local.testing
  hours = {
    zone  = "Asia/Seoul"
    start = "0 9 * * *"
    stop  = "0 18 * * *"
  }
  name       = local.testing ? "tracksync-test" : "tracksync-prod"
  release_id = local.testing ? "tracksync-test-release" : "tracksync-release"
  role_id    = local.testing ? "tracksyncTestReleaseLookup" : "tracksyncReleaseLookup"
}

resource "google_compute_network" "prod" {
  name                    = local.name
  auto_create_subnetworks = false
}
resource "google_compute_subnetwork" "prod" {
  name          = local.name
  network       = google_compute_network.prod.id
  ip_cidr_range = local.testing ? "10.83.0.0/24" : "10.82.0.0/24"
}
resource "google_compute_firewall" "ingress" {
  for_each = {
    web = { ports = ["80", "443"], source = "0.0.0.0/0" }
    iap = { ports = ["22"], source = "35.235.240.0/20" }
  }
  name          = "${local.name}-${each.key}"
  network       = google_compute_network.prod.name
  target_tags   = [local.name]
  source_ranges = [each.value.source]
  allow {
    protocol = "tcp"
    ports    = each.value.ports
  }
}
resource "google_compute_address" "web" {
  name = local.name
}
resource "google_compute_disk" "state" {
  name = "${local.name}-state"
  type = "pd-balanced"
  size = 60
  lifecycle {
    prevent_destroy = true
  }
}
resource "google_compute_resource_policy" "daily" {
  name = "${local.name}-daily"
  snapshot_schedule_policy {
    schedule {
      daily_schedule {
        days_in_cycle = 1
        start_time    = "18:00"
      }
    }
    retention_policy {
      max_retention_days    = 7
      on_source_disk_delete = "KEEP_AUTO_SNAPSHOTS"
    }
  }
}
resource "google_compute_disk_resource_policy_attachment" "backup" {
  name = google_compute_resource_policy.daily.name
  disk = google_compute_disk.state.name
}
resource "google_compute_resource_policy" "hours" {
  count = local.schedule_enabled ? 1 : 0
  name  = "${local.name}-hours"
  instance_schedule_policy {
    time_zone = local.hours.zone
    vm_start_schedule {
      schedule = local.hours.start
    }
    vm_stop_schedule {
      schedule = local.hours.stop
    }
  }
}

resource "google_compute_instance" "prod" {
  name                = local.name
  machine_type        = local.machine_type
  resource_policies   = google_compute_resource_policy.hours[*].self_link
  tags                = [local.name]
  deletion_protection = true
  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2404-lts-amd64"
      size  = 40
      type  = "pd-balanced"
    }
  }
  attached_disk {
    source      = google_compute_disk.state.id
    device_name = "tracksync-state"
  }
  network_interface {
    subnetwork = google_compute_subnetwork.prod.id
    access_config {
      nat_ip = google_compute_address.web.address
    }
  }
  metadata = {
    enable-oslogin         = "TRUE"
    block-project-ssh-keys = "TRUE"
    startup-script         = file("${path.module}/bootstrap.sh")
  }
  shielded_instance_config {
    enable_secure_boot = true
  }
}
output "ipv4" {
  value = google_compute_address.web.address
}

resource "google_service_account" "release" {
  account_id = local.release_id
}
resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = local.release_id
}
resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  attribute_mapping = {
    "google.subject"          = "assertion.sub"
    "attribute.repository_id" = "assertion.repository_id"
  }
  attribute_condition = join(" && ", [
    "assertion.repository_id == '1401006530'",
    "assertion.ref == 'refs/heads/main'",
    "assertion.sub == 'repo:daven-park/TrackSync:environment:${local.environment}'",
    "assertion.workflow_ref == 'daven-park/TrackSync/.github/workflows/release.yml@refs/heads/main'"
  ])
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}
resource "google_service_account_iam_member" "github" {
  service_account_id = google_service_account.release.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository_id/1401006530"
}
resource "google_compute_instance_iam_member" "release" {
  instance_name = google_compute_instance.prod.name
  role          = "roles/compute.osAdminLogin"
  member        = "serviceAccount:${google_service_account.release.email}"
}
resource "google_iap_tunnel_instance_iam_member" "release" {
  instance = google_compute_instance.prod.name
  zone     = "asia-northeast3-a"
  role     = "roles/iap.tunnelResourceAccessor"
  member   = "serviceAccount:${google_service_account.release.email}"
}
resource "google_project_iam_custom_role" "lookup" {
  role_id     = local.role_id
  title       = "TrackSync release VM discovery"
  permissions = ["compute.projects.get", "compute.instances.list", "resourcemanager.projects.get"]
}
resource "google_project_iam_member" "lookup" {
  project = "tracksync-516502"
  role    = google_project_iam_custom_role.lookup.name
  member  = "serviceAccount:${google_service_account.release.email}"
}
output "github_provider" {
  value = google_iam_workload_identity_pool_provider.github.name
}
output "release_account" {
  value = google_service_account.release.email
}
