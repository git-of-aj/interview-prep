### Helm
- it renders a chart into Kubernetes resource definitions and uses the Kubernetes API to create/update those resources.

- To use Helm with Azure Kubernetes Service (AKS), you do not install Helm inside the cluster. Since Helm v3, it is a client-only tool. You install the Helm CLI on your local machine (or use Azure Cloud Shell, where it is pre-installed) and connect it to your AKS cluster

- Git is your source of truth for configuration and code.

- A Helm registry is your PLaystore... distribution mechanism for reusable, versioned charts. It stores `tgz` file that deploys k8s workloads

- Your deployment pipeline or GitOps controller is responsible for deploying a particular version into an environment.

 # 1\. Helm Terminology

 | Term | Meaning |
| --- | --- |
| **Helm** | Kubernetes package manager |
| **Chart** | Package / blueprint containing Kubernetes resources |
| **Repository** | Location where Charts are shared |
| **Values** | Configuration supplied to a Chart |
| **Release** | Installed instance of a Chart |
| **Helm Client** | The `helm` CLI |
| **Helm Library** | Helm's underlying engine/library used to perform Helm operations |


2. ## Helm Commands
```txt
helm lint path

helm template [RELEASE_NAME] [CHART_PATH] [FLAGS]
- skips server-side Kubernetes API validation.

helm install [RELEASE_NAME] [CHART_PATH] --dry-run=client --debug

--dry-run=client (offline template/release simulation) or --dry-run=server (validates against a reachable Kubernetes API server)

helm show values .
-- shows variables used in templates.. i.e see available values for customization, like: 
replicas: 5
image: nginx
tag: latest

helm list
- helm list (without flags) only searches the current active kubectl context's namespace—not all namespaces

helm package filepath
- creates tar.gzp file once u ready to push to playstore

helm push tgz-file-path oci://container-registry-name/
- push for everyone's use

helm install acrhelm oci://acr8r.azurecr.io/helm/nginxapp --version 1.0.0 --dry-run=server
- Run helm install to install the Helm chart you pushed to the registry. The chart tag is passed using the --version parameter. Specify a release name such as myhelmtest, or pass the --generate-name parameter. 

The helm get manifest
- command downloads and prints the rendered Kubernetes YAML manifests for a deployed Helm release
```

- Push to ACR without secrets
- in devops, create app registration with ACRpull permission then provide it as username and password to ACR login to other tenant..

```sh
az acr login -n acr8r --expose-token --output tsv --query accessToken it has "username": "00000000-0000-0000-0000-000000000000"

$ACR_NAME="acr8r" 
$TOKEN=az acr login -n acr8r --expose-token --output tsv --query accessToken
echo "$TOKEN" | helm registry login "${ACR_NAME}.azurecr.io" --username "00000000-0000-0000-0000-000000000000" --password-stdin
# check $token.. username is by-default 0000-0000
```

### Errors: 
- `helm template test-release .` file name sensitive - should be yaml not yml 
> Error: unable to detect chart at C:\Users\anana\Downloads\K8s To-Do-app\k8s\nginx-app-helm\Chart.yaml: open C:\Users\anana\Downloads\K8s To-Do-app\k8s\nginx-app-helm\Chart.yaml: The system cannot find the file specified.
- give chartName = all lowercase else

- `helm install this-is-release-name .`
> level=ERROR msg="release name check failed" error="cannot reuse a name that is still in use"
> Error: INSTALLATION FAILED: release name check failed: cannot reuse a name that is still in use
> If you want to remove the existing release and install fresh, run helm uninstall this-is-release-name

- `helm push .\nginxApp-1.0.0.tgz oci://acr8r.azurecr.io/helm`
> Error: invalid reference: invalid repository "helm/nginxApp"
- OCI repository names must be all lowercase—uppercase letters like A in nginxApp are rejected as invalid OCI repository references.

### helm test and hooks  - learn
- helm test and hooks spin up some pods to check your specified conditions

 ### Helm search

```
helm search hub
        ↓
Artifact Hub

helm search repo
        ↓
Locally configured Helm repositories
```

 ## Helm Model

```
              Chart
                +
          values.yaml
                +
             --set
                ↓
              Helm
                ↓
      Kubernetes manifests
                ↓
       Kubernetes API Server
                ↓
      ┌─────────┼─────────┐
      ↓         ↓         ↓
 Deployment   Service   ConfigMap
      ↓
    Pods
```

 # 14\. Helm

 ## What is Helm?

 **Helm is a package manager for Kubernetes.**

 It allows you to package Kubernetes resources into reusable **Charts** and install those Charts as **Releases**.

 The basic relationship is:

```
Helm
  ↓
Chart + Values
  ↓
Kubernetes manifests
  ↓
Kubernetes API Server
  ↓
Kubernetes resources
```

---

 # 15\. Helm with AKS

 When using Helm with **Azure Kubernetes Service (AKS)**, Helm does not need to be installed inside the Kubernetes cluster.

 Since Helm v3, Helm is primarily a **client-side CLI**.

 You can install the Helm CLI:

 - On your local machine
- In Azure Cloud Shell
- In a CI/CD environment

 Your Helm client communicates with the Kubernetes API server.

 Conceptually:

```
Your machine
     │
     │ Helm CLI
     ↓
Kubeconfig
     ↓
AKS API Server
     ↓
Kubernetes resources
```

---

 # 16\. Helm Uses kubeconfig

 Helm uses your Kubernetes client configuration (`kubeconfig`).

 By default, Helm uses the **current Kubernetes context**.

 Check the current context:

```
kubectl config current-context
```

 List available contexts:

```
kubectl config get-contexts
```

 Switch context:

```
kubectl config use-context <context-name>
```

 Therefore, before running Helm commands against AKS, make sure your local Kubernetes authentication/context is configured correctly.

 For example:

```
az aks get-credentials \
  --resource-group <resource-group> \
  --name <aks-cluster>
```

 Then verify:

```
kubectl get nodes
```

---

 # 17\. Helm Architecture

 A useful mental model is:

```
                 Helm Chart
                     +
                 values.yaml
                     +
                 --set options
                     ↓
                   Helm
                     ↓
            Kubernetes manifests
                     ↓
            Kubernetes API Server
                     ↓
        ┌────────────┬─────────────┐
        ↓            ↓             ↓
   Deployment     Service      ConfigMap
        ↓
       Pods
```

---

### Simple mental model

```
Chart
  =
Blueprint / Package

Release
  =
Installed instance of that Chart
```

 For example:

```
Chart:
  nginx

Release:
  my-nginx
```

 The same Chart can therefore be installed multiple times as different Releases.

---

 # 19\. Helm Chart Sources

 Helm Charts can come from different sources, including:

 - Helm repositories
- OCI-compliant registries
- Cloud container registries
- Public Chart repositories
- Artifact Hub

---

 # 20\. Artifact Hub

 Artifact Hub is a catalog for finding Kubernetes-related packages, including Helm Charts.

 Search:

 https://artifacthub.io/packages/search?kind=0

 For example, searching for:

```
helm search hub argo-cd
```

 can return an Artifact Hub result for the Argo CD Helm Chart.

 Conceptually:

```
helm search hub
       ↓
Artifact Hub
       ↓
Charts from many publishers/repositories
```

---

 # 21\. `helm search hub` vs `helm search repo`

 These commands search different things.

 ## `helm search hub`

```
helm search hub argo-cd
```

 Searches **Artifact Hub**.

```
helm
 ↓
Artifact Hub
 ↓
Charts from many repositories
```

 It can therefore discover Charts that you have **not added as local Helm repositories**.

---

 ## `helm search repo`

```
helm search repo argo
```

 Searches the Helm repositories that you have already added locally.

 For example:

```
helm repo add <repo-name> <repo-url>
```

 Then:

```
helm repo update
```

 And:

```
helm search repo <repo-name>
```

 Conceptually:

```
helm repo add
      ↓
Local Helm repository configuration
      ↓
helm search repo
      ↓
Search locally configured repositories
```

 ### Key difference

 | Command | Searches |
| --- | --- |
| `helm search hub` | Artifact Hub |
| `helm search repo` | Repositories configured in your local Helm client |

---

 # 22\. Helm Cheat Sheet

```
┌──────────────────────────────────────────────────────────┐
│                    HELM CHEAT SHEET                      │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  1. Helm         = Kubernetes package manager             │
│                                                          │
│  2. Chart        = Package / blueprint                    │
│                                                          │
│  3. Repository   = Place where Charts are shared          │
│                                                          │
│  4. Values       = Configuration supplied to a Chart      │
│                                                          │
│  5. Release      = Installed instance of a Chart           │
│                                                          │
│  6. Helm Client  = `helm` CLI                              │
│                                                          │
│  7. Helm Library = Engine performing Helm operations       │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

