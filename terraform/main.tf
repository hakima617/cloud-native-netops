terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

provider "docker" {}

# Construction de l'image Docker à partir du Dockerfile existant
# Le hash du code source déclenche un rebuild automatique si un .py a changé
resource "docker_image" "netops_flask" {
  name = "netops-flask:v1"
  build {
    context = "${path.module}/.."
  }

  triggers = {
    dir_sha1 = sha1(join("", [for f in fileset("${path.module}/..", "**/*.py") : filesha1("${path.module}/../${f}")]))
  }
}

# Export de l'image en .tar et import dans containerd de K3s
# (équivaut à "docker save" + "k3s ctr images import")
resource "null_resource" "import_image_k3s" {
  triggers = {
    image_id = docker_image.netops_flask.image_id
  }

  provisioner "local-exec" {
    command = <<-EOT
      docker save netops-flask:v1 -o ${path.module}/../netops-flask.tar
      sudo k3s ctr images import ${path.module}/../netops-flask.tar
    EOT
  }

  depends_on = [docker_image.netops_flask]
}

# Application du manifeste K3s existant et redémarrage du déploiement
resource "null_resource" "deploy_k3s" {
  triggers = {
    image_id = docker_image.netops_flask.image_id
  }

  provisioner "local-exec" {
    command = <<-EOT
      sudo k3s kubectl apply -f ${path.module}/../deploy/k3s-deployment.yaml
      sudo k3s kubectl rollout restart deployment/netops-flask
      sudo k3s kubectl rollout status deployment/netops-flask --timeout=90s
    EOT
  }

  depends_on = [null_resource.import_image_k3s]
}
