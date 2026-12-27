| Probe Type | Purpose | Action on Failure | Best Used For |
| :--- | :--- | :--- | :--- |
| **Startup** | Checks if the application inside the container has finished initializing. | Kills and restarts the container; blocks liveness and readiness checks until it succeeds. | Slow-starting or legacy apps that need extra boot time. |
| **Liveness** | Checks if the application is still running and responsive. | Kills and restarts the container (based on the Pod's restartPolicy). | Catching deadlocks or frozen processes that require a restart. |
| **Readiness** | Checks if the application is ready to accept network traffic. | Removes the Pod's IP from Service load balancers without restarting it. | Temporary high load, warming up caches, or waiting for downstream databases. |

```txt
k describe svc/nginx
Endpoints:                10.244.1.57:80,10.244.0.130:80 ===> this is ip of pods

k get svc -n ns-this-is-release-name
NAME                       TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)        AGE
svc-this-is-release-name   LoadBalancer   10.0.215.27   10.224.0.6    80:30530/TCP   67s
```
* **NAME** (`svc-this-is-release-name`): The name of the Kubernetes Service resource in that namespace.
* **TYPE** (`LoadBalancer`): Exposes the Service externally using a cloud provider load balancer on top of a `NodePort` and `ClusterIP`.
* **CLUSTER-IP** (`10.0.215.27`): Internal virtual IP inside the cluster service network used for in-cluster routing and DNS.
* **EXTERNAL-IP** (`10.224.0.6`): Load balancer IP (here a private VNet IP due to the internal LB annotation) used to reach the Service from outside the cluster.
* **PORT(S)** (`80:30530/TCP`): Maps external/Service TCP port `80` to cluster `NodePort` `30530` (and then to pod `targetPort` `80`).
* **AGE** (`67s`): How long ago the Service was created.


- Service CIDR gives the virtual IP address range used for Kubernetes Service objects (ClusterIPs)—including the internal DNS service IP (10.0.0.10 in your cluster)—rather than real network interfaces on nodes or pods.

- POD CIDR virtual overlay for pods

- so for firewall give k8s agentpool vmss vnet ip

> kubectl rollout status deployment/nginx error: deployment "nginx" exceeded its progress deadline

- error: deployment "nginx" exceeded its progress deadline means Kubernetes waited for progressDeadlineSeconds (default is 600 seconds / 10 minutes) without enough new nginx-74655b4b48-* pods becoming Ready (1/1). The Deployment does not automatically roll back on its own—it leaves the rollout paused while your existing healthy pods keep running.


### Envoy Gateway
- envoy created public ip and attached to existing load balancer 
- Gateway API role: Envoy Gateway forwards HTTP/HTTPS traffic to a Kubernetes Service via backendRefs. It does not take over or convert an existing LoadBalancer Service into a Gateway.
- It runs as pods :  `k get po -n envoy-gateway-system`
- httpRoute = app gw Backend Rules , Gateway = app gw listner (where request first hits) , gatewayclass = app gw SKU/types
- gatewayclass = which provider will be used in cluster. Only useful when u gotta hv multiple providers like envoy for internal traffic and nginx for ext traffic || gateway = load balancer which will do real work || httroute/grpcroute = the real routing rules.
- how to pick provider: https://notes.kodekloud.com/docs/Gateway-API-with-NGINX-Fabric-Gateway/Core-Gateway-API-Resources/GatewayClass-and-Provider-Selection/page

> The circuit breaker pattern is a resilience design pattern that stops a microservice from repeatedly calling a failing or slow downstream service, preventing cascading failures and thread exhaustion. ENOY can configure it 

### Scaling
- Kubernetes supports manual scaling of workloads.
- Horizontal scaling (available by default) can be done using the kubectl CLI.
- For vertical scaling, you need to patch the resource definition of your workload.
- VPA doesn't come with Kubernetes by default, but is a an add-on that you or a cluster administrator may need to deploy before you can use it.
- You will need to have the Metrics Server installed to your cluster for the VPA to work.
> why use HPA when u can edit replica in deployment yaml
```yml
Deployment replicas yaml file:
"I want N Pods."

HPA:
"I want between MIN and MAX Pods,
and Kubernetes should decide N based on metrics."

kubectl autoscale deployment php-apache --cpu=50% --min=1 --max=10
OR
kubectl get hpa
OR YAML: 

apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  minReplicas: 3
  maxReplicas: 10

  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70

```
- This is important: HPA doesn't require all conditions to be true simultaneously. It evaluates each configured metric and uses the metric that results in the highest desired replica count.
```yml
  spec:
  minReplicas: 2
  maxReplicas: 10

  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70

    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```
