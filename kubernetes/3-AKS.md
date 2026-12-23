# Code Samples on HandOn Day 3 folder !!
> Secrets though mounted via Key vault is visible as plain-text inside container.
- Secret Content is Mounted on Pod Start and restart
- Then the volume is mounted in the pod as `tmpfs` and the secret contents are written to the volume.
- you should see the new mounted content at the volume path specified in your deployment yaml.
- tmpfs is a temporary, in-memory Linux filesystem that dynamically uses RAM (and swap, unless disabled) instead of a block device, wiping its contents on unmount or reboot.

## StorageClass
- A StorageClass provides a way for administrators to describe the classes (variety or types) of storage they offer.
- cluster admin should create and expose variety of storageClassName.
- You can mark a StorageClass as the default for your cluster
- When a PVC does not specify a storageClassName, the default StorageClass is used.
> You should try to only have one StorageClass in your cluster that is marked as the default. [Most recent one is used] The reason that Kubernetes allows you to have multiple default StorageClasses is to allow for seamless migration.
- Storage class decides if Disk is expanded can you expand PVC in container `IMPORTANT`
```sh
kubectl get storageclass managed-csi \
  -o jsonpath='{.allowVolumeExpansion}{"\n"}'
# true means you can expand
```
- Each StorageClass has a **provisioner** that determines what volume plugin (Azure files, local or NFS etc) is used for provisioning PVs. This field must be specified.

```sh
k get storageclass
NAME                     PROVISIONER          RECLAIMPOLICY   VOLUMEBINDINGMODE      ALLOWVOLUMEEXPANSION   AGE
azurefile                file.csi.azure.com   Delete          Immediate              true                   16m
managed-csi              disk.csi.azure.com   Delete          WaitForFirstConsumer   true                   16m
managed-csi-premium      disk.csi.azure.com   Delete          WaitForFirstConsumer   true                   16m
```
- **NAME** — The name of the StorageClass, e.g. `azurefile`.
- **PROVISIONER** — The Kubernetes CSI driver that creates the actual storage, here `file.csi.azure.com` (Azure Files).
- **RECLAIMPOLICY** — What happens to the PersistentVolume (PV) when its PVC is deleted; `Delete` means the underlying storage is deleted too.
- **VOLUMEBINDINGMODE** — When Kubernetes binds/provisions the PV; `Immediate` means it happens as soon as the PVC is created.
- **ALLOWVOLUMEEXPANSION** — Whether an existing volume can be resized; `true` means yes.
- **AGE** — How long ago the StorageClass was created; `16m` = 16 minutes ago.

```txt
                    Do multiple pods/nodes
                    need the SAME filesystem?
                           |
                    +------+------+
                    |             |
                   YES            NO
                    |             |
              Azure Files     Azure Disk
              azurefile       managed-csi
                    |             |
             Need high          Need high
             performance?       performance?
                |                  |
           +----+----+        +----+----+
           |         |        |         |
          NO        YES      NO        YES
           |         |        |         |
      azurefile   azurefile  managed   managed-csi-
      -csi        -csi-      -csi      premium
                  premium
```

- [Even Azure Blob can be used as CSI driver](https://learn.microsoft.com/en-us/azure/aks/csi-storage-drivers?pivots=azure-blob)

## PersistentVolume 
- abstracts details of how storage is provided from how it is consumed.
- PersistentVolume =  piece of storage in the cluster.  provisioned by an administrator or dynamically provisioned using Storage Classes.
- This API object captures the details of the implementation of the storage, be that NFS, iSCSI, or a cloud-provider-specific storage system.
- Types of Persistent volumes - CSI, Azure Disk, File share, EBS, EFS, anyother NFS, ISCI - [K8s Docs](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#types-of-persistent-volumes)

### PVC
- PersistentVolumeClaim (PVC) is a request for storage by a user.
- Just like Pods consume node resources and PVCs consume PV resources.
- PersistentVolumes can be configured to be expandable. This allows you to resize the volume by editing the corresponding PVC object, requesting a new larger amount of storage.
-  underlying StorageClass has the field allowVolumeExpansion set to true.
> Note: You can only use the volume expansion feature to grow a Volume, not to shrink it.
- Claims can request specific size and access modes (e.g., they can be mounted ReadWriteOnce, ReadOnlyMany, ReadWriteMany, or ReadWriteOncePod, see [AccessModes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes).

#### YOu can Edit PV or PVC after creation, Like here tried changing underlying resourceID:
```txt
 nano pv.yml 
ananay [ ~ ]$ k apply -f pv.yml 
The PersistentVolume "azure-disk-pv" is invalid: spec.persistentvolumesource: Forbidden: spec.persistentvolumesource is immutable after creation
@@ -22,7 +22,7 @@
  "StorageOS": null,
  "CSI": {
   "Driver": "disk.csi.azure.com",
-  "VolumeHandle": "/subscriptions/99d8f8e9-1b37-4b2d-b102-416a5bc55c43/resourceGroups/k8ss/providers/Microsoft.Compute/disks/aks-disk",
+  "VolumeHandle": "/subscriptions/99d8f8e9-1b37-4b2d-b102-416a5bc55c43/resourceGroups/k8ss/providers/Microsoft.Compute/disks/aks-disk2",
   "ReadOnly": false,
   "FSType": "",
   "VolumeAttributes": {
```

> My assumption was even though I have a azure disk of 1024 GiB but since in k8s PV (110 GB) and PVC (90 GB), I expected to see 90 GB inside container on running df -h\
```txt
Kubernetes does not automatically do:

1024 GiB Azure disk
       ↓
partition to 110 GiB
       ↓
filesystem 110 GiB

And a PVC requesting 90 GiB doesn't cause another partition:
```
- this is different with dynamically provisioned disks
- If you create a PVC like:
```yml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-pvc
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: managed-csi
  resources:
    requests:
      storage: 90Gi
```
- and the Azure Disk CSI driver dynamically provisions the disk, Kubernetes/CSI will normally create an Azure disk sized according to the request (subject to the storage class/driver behavior).
-----------
> 💡 Migrating to CSI drivers from in-tree (means the code logic to connects resides in main k8s code, so volume provider can only do bugFix when k8s releases a patch) plugins
# ChatGPT:
Sure. The easiest way to understand this is to first separate **persistent storage** from **ephemeral storage**.

 A **CSI driver** is the component that knows how to talk to a storage system. Kubernetes gives you three ways to use that CSI driver from a Pod. A CSI driver is the component that lets Kubernetes communicate with an external storage system and make that storage available to Pods.

 ## 1\. Through a PersistentVolumeClaim — persistent storage

 This is the most common approach.

 The flow is:

```
Pod
 │
 │ uses
 ▼
PVC
 │
 │ binds to
 ▼
PV
 │
 │ managed by
 ▼
CSI Driver
 │
 ▼
Actual storage
(EBS / Azure Disk / EFS / etc.)
```

 For example:

```
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ebs-sc
  resources:
    requests:
      storage: 10Gi
```

 Then your Pod references the PVC:

```
apiVersion: v1
kind: Pod
metadata:
  name: my-app
spec:
  containers:
    - name: app
      image: nginx
      volumeMounts:
        - mountPath: /data
          name: data

  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: my-data
```

 The important part is:

```
persistentVolumeClaim:
  claimName: my-data
```

 The Pod doesn't directly deal with EBS.

 It says:

 > "Give me the storage represented by this PVC."

 Kubernetes/CSI handles the rest.

 ### What happens if the Pod dies?

 The storage **can remain**.

 That's why it's called **persistent**.

 For example:

```
Pod
 │
 ▼
PVC ────> PV ────> EBS volume
                     │
                     │ remains
                     ▼
                  10 GiB
```

 A new Pod can mount the same PVC.

 This is what you'd typically use for things like:

 - databases
- application data
- user uploads
- persistent files

---

 # 2\. Generic ephemeral volume

 Now let's say you don't actually want the storage to survive the Pod.

 You want:

 > "When this Pod starts, give it a fresh volume. When this Pod is deleted, delete that volume."

 That's where a **generic ephemeral volume** comes in.

 Interestingly, it still uses a **StorageClass and CSI driver**.

 Example:

```
apiVersion: v1
kind: Pod
metadata:
  name: my-app
spec:
  containers:
    - name: app
      image: nginx
      volumeMounts:
        - mountPath: /scratch
          name: scratch

  volumes:
    - name: scratch
      ephemeral:
        volumeClaimTemplate:
          spec:
            storageClassName: ebs-sc
            accessModes:
              - ReadWriteOnce
            resources:
              requests:
                storage: 10Gi
```

 Notice something interesting:

 There is **no PVC that you manually created**.

 You put a PVC template inside the Pod:

```
ephemeral:
  volumeClaimTemplate:
```

 Kubernetes effectively does this for you:

```
Pod created
   │
   ▼
Kubernetes creates PVC
   │
   ▼
CSI driver creates volume
   │
   ▼
Pod uses volume
```

 When the Pod is deleted:

```
Pod deleted
   │
   ▼
ephemeral PVC deleted
   │
   ▼
CSI volume deleted
```

 So:

```
Generic ephemeral volume
=
"Create a temporary PVC for this Pod."
```

 This is useful for things like temporary scratch space where you want **real CSI-backed storage**, but don't need the data after the Pod disappears.

---

 # 3\. CSI ephemeral volume

 This one is slightly different.

 Here you tell Kubernetes:

 > "Use this CSI driver to provide a temporary volume directly to this Pod."

 Example:

```
apiVersion: v1
kind: Pod
metadata:
  name: my-app
spec:
  containers:
    - name: app
      image: nginx
      volumeMounts:
        - mountPath: /data
          name: my-volume

  volumes:
    - name: my-volume
      csi:
        driver: example.csi.k8s.io
        volumeAttributes:
          foo: bar
```

 Notice that there is:

 - no PVC
- no PV
- no StorageClass

 Instead:

```
Pod
 │
 │ directly asks
 ▼
CSI driver
 │
 ▼
temporary storage
```

 But there's an important catch:

 > **The CSI driver itself must support ephemeral volumes.**

 That's what the Kubernetes documentation means by:

 > "with a CSI ephemeral volume if the driver supports that"

 Not every CSI driver supports this mode.

---

 # So what's the difference?

 Here's the easiest comparison:

 |  | PVC | Generic ephemeral | CSI ephemeral |
| --- | --- | --- | --- |
| Persistent? | ✅ Yes | ❌ No | ❌ No |
| PVC involved? | ✅ Yes | ✅ Automatically created | ❌ No |
| PV involved? | ✅ Yes | Usually yes, dynamically provisioned | ❌ No |
| StorageClass? | Usually | Usually | ❌ |
| CSI driver? | ✅ | ✅ | ✅ |
| Driver must specifically support ephemeral? | No | No | **Yes** |
| Survives Pod deletion? | Usually ✅ | ❌ | ❌ |

Think of them like this:

 ### PVC

 > **"I need storage that belongs to my application."**

```
Pod → PVC → PV → CSI → Storage
                         ↑
                    stays around
```
| Layer                             | Question it answers                                             | Example                  |
| --------------------------------- | --------------------------------------------------------------- | ------------------------ |
| Pod                               | Which storage do I need to use?                                 | `/data`                  |
| PVC (PersistentVolumeClaim)       | How much storage and what access do I need?                     | `100Gi`, `ReadWriteOnce` |
| PV (PersistentVolume)             | What actual Kubernetes storage resource satisfies that request? | `100Gi Azure Disk`       |
| CSI (Container Storage Interface) | How do I communicate with the storage system?                   | `disk.csi.azure.com`     |
| Storage                           | Where are the actual bytes stored?                              | `Azure Managed Disk`     |

 ### Generic ephemeral

 > **"I need a temporary storage volume, but provision it using the normal PVC/StorageClass machinery."**

```
Pod
 │
 └── ephemeral volume
       │
       ▼
   temporary PVC
       │
       ▼
      PV
       │
       ▼
      CSI
       │
       ▼
    Storage

Pod deleted → everything gets cleaned up
```

 ### CSI ephemeral

 > **"I want this CSI driver to provide a temporary volume directly for my Pod."**

```
Pod → CSI driver → temporary volume

Pod deleted → volume disappears
```

---

 ## Why are there two kinds of ephemeral volumes?

 This is the part that often confuses people.

 **Generic ephemeral volumes** use Kubernetes' normal dynamic provisioning mechanism:

```
Pod
 ↓
PVC
 ↓
StorageClass
 ↓
CSI driver
```

 Therefore, they work with CSI drivers that support **normal dynamic provisioning**.

 **CSI ephemeral volumes** bypass the PVC/PV provisioning mechanism:

```
Pod
 ↓
CSI driver
```

 This gives the CSI driver more direct control, but therefore the **CSI driver must explicitly implement support for ephemeral volumes**.

---

 ## A practical example

 Imagine you're running a web application.

 ### Case 1 — User uploads

 You need the files tomorrow even if the Pod restarts.

 Use:

```
PVC → PV → CSI → EBS/EFS/Azure Disk/etc.
```

 ### Case 2 — Temporary processing

 Your application needs 20 GB of scratch space while processing a video.

 You don't care about the data after the Pod finishes.

 Generic ephemeral volume can be appropriate:

```
Pod
 ↓
Generic ephemeral
 ↓
temporary PVC/PV
 ↓
CSI storage
```

 ### Case 3 — CSI driver provides special temporary storage

 Suppose a CSI driver specifically implements an ephemeral volume mechanism for some specialized storage functionality.

 Then you can use:

```
Pod
 ↓
CSI ephemeral volume
 ↓
CSI driver
```

## DEMO - Attach Azure Disk AKS
- By default AKS has Azure Disk CSI Driver
```sh
kubectl get pods -n kube-system | grep -i disk
csi-azuredisk-node-gbfd2                               3/3     Running   0              4h9m
csi-azuredisk-node-p9ttm                               3/3     Running   0              4h9m
ananay [ ~ ]$ kubectl get csidriver
NAME                 ATTACHREQUIRED   PODINFOONMOUNT   STORAGECAPACITY   TOKENREQUESTS                REQUIRESREPUBLISH   MODES                  AGE
disk.csi.azure.com   true             false            false             <unset>                      false               Persistent             4h11m
file.csi.azure.com   false            true             false             api://AzureADTokenExchange   true                Persistent,Ephemeral   4h11m
```


Yes — that is expected for **AKS**.

 Even if you selected **no optional add-ons**, Azure Disk CSI can still be present because it is a **built-in AKS infrastructure component**, not an optional addon in the usual sense.

 Your output:

```
csi-azuredisk-node-gbfd2   3/3 Running
csi-azuredisk-node-p9ttm   3/3 Running
```

 means the **Azure Disk CSI node plugin is already running on your AKS nodes**.

 ### What you're seeing

 AKS deploys the Azure Disk CSI driver components into `kube-system`, including the node DaemonSet:

```
kubectl get daemonset -n kube-system | grep azuredisk
```

 You'll likely see:

```
csi-azuredisk-node    2    2    2    2    2
```

 The `csi-azuredisk-node` pods run on each node because the driver needs to perform operations such as:

```
Azure Managed Disk
       |
       | attach
       v
    AKS Node
       |
       | mount
       v
     Pod
```

 There is also a controller component responsible for provisioning/attaching volumes. Check:

```
kubectl get pods -n kube-system | grep -i azuredisk
```

 You should see both **node** and **controller** components.

 ### Check the CSI driver registration

 Run:

```
kubectl get csidriver
```

 You should see:

```
disk.csi.azure.com
file.csi.azure.com
```

 The important one for our demo is:

```
disk.csi.azure.com
```

 You can inspect it:

```
kubectl describe csidriver disk.csi.azure.com
```

 ### And check your existing StorageClasses

 Before creating our own:

```
kubectl get storageclass
```

 On a typical AKS cluster you'll often find something like:

```
NAME                      PROVISIONER          RECLAIMPOLICY
managed-csi               disk.csi.azure.com   Delete
managed-csi-premium       disk.csi.azure.com   Delete
```

 If `managed-csi` is already there, **you don't actually need to create another StorageClass for the demo**.

 You can simply use:

```
spec:
  storageClassName: managed-csi
```

 So your simplest demo can be:

```
AKS
 │
 ├── Azure Disk CSI driver (already installed by AKS)
 │
 ├── StorageClass: managed-csi (likely already present)
 │
 ├── PVC: 10Gi
 │
 └── Deployment
       │
       └── /data
              │
              └── Azure Managed Disk
```

 The interesting thing to understand next is **who actually creates the Azure disk and how it gets attached to the VM/node**. That's where CSI becomes much clearer.

 The key takeaway is:

 > **CSI is the storage interface/driver mechanism. PVC, generic ephemeral, and CSI ephemeral are three different ways a Pod can consume storage through that mechanism.**

 And **"ephemeral" means the storage is tied to the Pod's lifetime, not that CSI itself is ephemeral.**

## Practical experience

| Access mode | Meaning |
| --- | --- |
| **ReadWriteOnce (RWO)** | Read/write from one node |
| **ReadOnlyMany (ROX)** | Read-only from multiple nodes |
| **ReadWriteMany (RWX)** | Read/write from multiple nodes |
| **ReadWriteOncePod (RWOP)** | Read/write by only one pod |

> Pod stuck in `nginx-77d8d866d-cfb7p   0/1     ContainerCreating   0          6m35s`

```txt
Events:
  Type     Reason              Age   From                     Message
  ----     ------              ----  ----                     -------
  Normal   Scheduled           94s   default-scheduler        Successfully assigned pvc-demo/nginx-77d8d866d-nlvf6 to aks-agentpool-39318956-vmss000001
  Warning  FailedAttachVolume  95s   attachdetach-controller  Multi-Attach error for volume "pvc-72b95f22-471c-4590-81d4-067c1c1363bb" Volume is already used by pod(s) nginx-77d8d866d-f48g4
```
```yml
accessModes:
  - ReadWriteOnce
```
- means one node, not necessarily "one pod." For Multi Attach use `Azure Files`. That's why some Pods are `RUNNING` others not
```txt
k get po -o wide
NAME                    READY   STATUS              RESTARTS   AGE   IP             NODE                                NOMINATED NODE   READINESS GATES
nginx-77d8d866d-6dxb2   0/1     ContainerCreating   0          28s   <none>         aks-agentpool-39318956-vmss000001   <none>           <none>
nginx-77d8d866d-6sjjm   1/1     Running             0          28s   10.244.0.72    aks-agentpool-39318956-vmss000000   <none>           <none>
nginx-77d8d866d-9rt95   1/1     Running             0          28s   10.244.0.117   aks-agentpool-39318956-vmss000000   <none>           <none>
nginx-77d8d866d-fhvfj   1/1     Running             0          28s   10.244.0.227   aks-agentpool-39318956-vmss000000   <none>           <none>
nginx-77d8d866d-jqks7   0/1     ContainerCreating   0          28s   <none>         aks-agentpool-39318956-vmss000001   <none>           <none>
nginx-77d8d866d-qz7q5   0/1     ContainerCreating   0          28s   <none>         aks-agentpool-39318956-vmss000001   <none>           <none>
```
- [TESTED PRACTICALLY]: Data changed by Pod 1 visible in POD connected to same PVC 
- A StatefulSet can give each replica its own PVC:

### COnnection to Azure
The important line is:

> volume.kubernetes.io/storage-provisioner: disk.csi.azure.com

and your StorageClass is:

> managed-csi

- AKS's disk.csi.azure.com driver dynamically provisions Azure Managed Disks for this type of PVC
- `kubectl get pv pvc-72b95f22-471c-4590-81d4-067c1c1363bb -o yaml`
```text
 csi:
    driver: disk.csi.azure.com
    volumeAttributes:
      csi.storage.k8s.io/pv/name: pvc-72b95f22-471c-4590-81d4-067c1c1363bb
      csi.storage.k8s.io/pvc/name: my-pvc-1
      csi.storage.k8s.io/pvc/namespace: pvc-demo
      requestedsizegib: "5"
      skuname: StandardSSD_ZRS
      storage.kubernetes.io/csiProvisionerIdentity: 1790846543059-9501-disk.csi.azure.com
    volumeHandle: /subscriptions/38e274f8-10b9-4348-bd1d-62d18e5458d1/resourceGroups/MC_1-oct_oct-1_centralindia/providers/Microsoft.Compute/disks/pvc-72b95f22-471c-4590-81d4-067c1c1363bb
```
>  RECLAIM POLICY: Delete. That's important for backups. If you delete the PVC, the dynamically provisioned PV can be deleted and the underlying Azure disk can be deleted as well.

### Scale azure disk // Use expanded disk in Pod

```sh
 kubectl get pvc my-pvc-1 -n pvc-demo
NAME       STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
my-pvc-1   Bound    pvc-72b95f22-471c-4590-81d4-067c1c1363bb   5Gi        RWO            managed-csi    <unset>                 143m
ojha [ ~ ]$ k edit pvc/my-pvc-1
persistentvolumeclaim/my-pvc-1 edited
ojha [ ~ ]$ kubectl get pvc my-pvc-1 -n pvc-demo
NAME       STATUS   VOLUME                                     CAPACITY   ACCESS MODES   STORAGECLASS   VOLUMEATTRIBUTESCLASS   AGE
my-pvc-1   Bound    pvc-72b95f22-471c-4590-81d4-067c1c1363bb   32Gi       RWO            managed-csi    <unset>                 145m
ojha [ ~ ]$ kubectl get pv pvc-72b95f22-471c-4590-81d4-067c1c1363bb \
  -o jsonpath='{.spec.capacity.storage}{"\n"}'
32Gi
ojha [ ~ ]$ k exec -it nginx-77d8d866d-9rt95 -- sh 
# df -h
Filesystem      Size  Used Avail Use% Mounted on
overlay         123G   11G  113G   9% /
tmpfs            64M     0   64M   0% /dev
/dev/root       123G   11G  113G   9% /etc/hosts
shm              64M     0   64M   0% /dev/shm
/dev/sdb         32G  1.3M   32G   1% /usr/share/nginx/html ========> SCALED
tmpfs           2.8G   12K  2.8G   1% /run/secrets/kubernetes.io/serviceaccount
tmpfs           4.0K     0  4.0K   0% /proc/acpi
```

### Connect Azure file share 
[MS Docs](https://learn.microsoft.com/en-gb/azure/storage/files/files-managed-identities?utm_source=chatgpt.com&tabs=portal&pivots=linux#configure-the-managed-identitys-access-property-on-your-storage-account)

## CSI Security :
- Namespace Access: Anyone with access to the namespace or its resources can execute commands inside Pods and view mounted secrets.
- Best practice is to restrict exec to pod. So Distroless Images: Using distroless container images can mitigate this risk, as exec will not work.
- Node Access: Individuals with SSH access to underlying nodes can access secrets. Such access should be restricted.
- Infrastructure Security: Unauthorized access to nodes or infrastructure indicates a compromised cluster. Restricting infrastructure access is recommended.
- Secret Encryption: Encrypting mounted secrets provides additional protection but introduces operational overhead, including encryption key management and rotation.
- Secrets Store CSI Driver reduces the blast radius of an attack by allowing applications to access only the secrets they need, rather than granting access to secrets across the entire Kubernetes cluster.
