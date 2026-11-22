# SQCRMP3 – Technical Troubleshooting & Recovery Guide
> Metric for 1 day granularity 1 min ==> restore vm ==> still can't rdp ==> vm => left side => run command me windows activate and rdp wala run kia ...

*Microsoft documents Windows Azure VM boot failures caused by corrupted system files, drivers and other OS-level problems. Restoring from a known-good backup is one recommended recovery option.*

- The original SQCRMP3 VM experienced a Windows startup failure and entered System Recovery Options. Azure Monitor also indicated intermittent OS disk I/O contention and possible memory pressure. Recovery was achieved by provisioning a replacement VM from backup, performing RDP diagnostics, and attaching the original production NIC. The replacement VM restored service while preserving the existing network identity. The exact contribution of RDPDiagnostics and the initiating cause of the original Windows startup failure remain under investigation.

Production service recovered Root cause not fully confirmed

## 1. User-reported symptoms

- Users could log in to SQCRMP3 but saw a black screen after authentication.
- SQL Server became unavailable.
- Dependent applications experienced production outages.
- RDP connectivity was unavailable or unreliable.
- VM remained unresponsive after stop/start attempts.
- Microsoft diagnostics showed Windows Recovery Mode and failure to complete normal startup.

## 2. What we checked

### Azure Monitor – Last 30 days and incident-day metrics

| Metric | Observed value | Interpretation |
| --- | --- | --- |
| CPU maximum | 41.99% | No CPU saturation indicated |
| Available memory minimum | 0% | Possible transient memory pressure |
| OS Disk IOPS consumed | 93% | Near provisioned IOPS limit |
| OS Disk Queue Depth maximum | 93.50 | Significant outstanding I/O spike |
| OS Disk Bandwidth consumed | 29% | No bandwidth saturation indicated |
| OS Disk Latency average | 0.87 ms | Low reported average; does not rule out short spikes |

Key findings:

- CPU exhaustion was not supported by the metrics.
- Memory pressure was possible but not confirmed.
- Storage IOPS utilization and queue depth showed significant spikes.
- The average disk latency did not establish sustained storage latency.
- SQL Server workload and OS disk contention required further investigation.

### Other infrastructure checks

- Microsoft confirmed Windows Recovery Mode.
- VM redeployment to another Azure host did not resolve the issue.
- Restore from 10-Nov backup did not resolve the issue.
- OS disk restore from 03-Nov provided temporary boot improvement, but the VM became unresponsive again.
- VM scaling from 4 to 16 vCPUs did not resolve the issue.
- OS disk upgraded from Standard HDD to Premium SSD did not resolve the issue.

## 3. Possible technical causes

Prioritize investigation in this order:

1. Windows OS/kernel, driver or boot configuration failure.
2. OS disk IOPS contention.
3. SQL Server workload generating excessive disk I/O.
4. Transient memory pressure caused by SQL Server or another process.
5. Azure VM-level storage performance limitations.
6. Filesystem or OS disk corruption.

Note: These are potential causes, not individually confirmed root causes.

## 4. Recovery steps – What fixed the issue?

The Cloud team used a new VM and retained the original production NIC.

## Recovery architecture

FailedOriginal VM

- Unresponsive Windows environment
- Recovery Mode
- Existing production NIC

Restore backup and provision replacement VM

New VMReplacement VM

- New VM resource and compute environment
- Restored OS state
- Working SQL Server environment

Detach original NIC from old VM and attach to new VM

Original production NIC

Preserved private IP, subnet and associated network configuration

Production restoredApplication connectivity successfully restored

### Why did this work?

- New VM: Replaced the previous VM resource and compute environment.
- Restored OS: Provided a usable operating system state, potentially avoiding the original OS/boot failure.
- Original NIC: Preserved the production private IP and network configuration.
- Database recovery: Made the database workload available again through the replacement environment.

The NIC did not repair the kernel. Replacing the VM and its OS environment was the significant recovery action.

Microsoft documents backup restoration and OS repair as recovery options for Windows Azure VM boot failures.

Microsoft Learn

+2

## 5. Post-recovery validation checklist

- [ ]Confirm Windows boots normally.
- [ ]Confirm RDP connectivity.
- [ ]Confirm SQL Server service is running.
- [ ]Confirm all production databases are online.
- [ ]Validate database consistency and recovery point.
- [ ]Confirm application connectivity.
- [ ]Check available memory under production workload.
- [ ]Monitor OS disk IOPS and queue depth.
- [ ]Check disk latency and throttling.
- [ ]Review Windows System and SQL Server error logs.
- [ ]Confirm backup jobs and monitoring are working.

## 6. Preventive actions

| Area | Recommended action |
| --- | --- |
| Operating system | Migrate Windows Server 2008 R2 to a supported version |
| SQL Server | Review memory configuration and expensive queries |
| Storage | Separate OS, database, transaction log and TempDB workloads where appropriate |
| Monitoring | Alert on disk IOPS, queue depth, latency and minimum available memory |
| High availability | Implement SQL Server HA/DR architecture |
| Backup | Test VM and database-level recovery regularly |
| Documentation | Maintain VM, NIC, IP and disk recovery procedures |

## 7. Useful Microsoft reference links

1. [Azure Disk Performance Metrics](<https://learn.microsoft.com/en-us/azure/virtual-machines/disks-metrics?utm_source=chatgpt.com>) – Understand IOPS, bandwidth, queue depth and latency.
2. [Troubleshoot Windows VM OS Boot Failure](<https://learn.microsoft.com/en-us/troubleshoot/azure/virtual-machines/windows/os-bucket-boot-failure?utm_source=chatgpt.com>) – Windows startup and recovery issues.
3. [Azure VM Boot Diagnostics](<https://learn.microsoft.com/en-us/troubleshoot/azure/virtual-machines/windows/boot-diagnostics?utm_source=chatgpt.com>) – Inspect boot screenshots and diagnostic output.
4. [Troubleshoot Windows VM Using a Recovery VM](<https://learn.microsoft.com/en-us/troubleshoot/azure/virtual-machines/windows/troubleshoot-recovery-disks-windows?utm_source=chatgpt.com>) – Attach failed OS disks for investigation.
5. [Troubleshoot Critical Service Failed](<https://learn.microsoft.com/en-us/troubleshoot/azure/virtual-machines/windows/troubleshoot-critical-service-failed-boot-error?utm_source=chatgpt.com>) – Investigate driver and system-file failures.
6. [Azure VM Monitoring Metrics Reference](<https://learn.microsoft.com/en-us/azure/virtual-machines/monitor-vm-reference?utm_source=chatgpt.com>) – Understand Azure monitoring metrics.

## 8. Final technical conclusion

What happened: SQCRMP3 became unresponsive, SQL Server became unavailable, and Windows entered Recovery Mode.

What we found: Azure Monitor showed significant OS disk IOPS and queue-depth spikes, alongside a minimum available-memory reading of zero. CPU saturation was not indicated.

What fixed it: The Cloud team provisioned a replacement VM from backup and attached the original production NIC, preserving the existing network identity.

Why it worked: The replacement VM provided a functioning compute and OS environment, while the original NIC maintained production connectivity.

Root cause status: The incident is consistent with an OS/VM-level failure potentially associated with storage I/O contention and memory pressure. The exact initiating failure remains unconfirmed without Windows crash-dump and SQL Server diagnostic evidence.

My recommendation: Document this as a successful VM replacement and recovery, rather than stating that a kernel crash caused by storage saturation has been conclusively proven.