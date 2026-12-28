### App Server becomes slow
- Patching happened on DB
- Backup Jobs of DB started taking more time
- IOPS choked: consistently high data disk IOPS utilization of approximately 95–100%, average disk latency of 387.94 ms, and an average queue depth of 212.63, indicating significant disk I/O contention.
![](images/disk-slow.png)
- App Server logs show no error, `even localhost was slow.`
![](images/disk-pressure.png)
- turned off backup on DB, disk iops drop, app became fast.

### AVD Space Issue 
- I had a discussion with Br Iraj to analyse his data and all these data in the machines are because of Onedrive Sync. The onedrive Sync is syncing all the data to the AVD VM. 
- Please stop this Sync and disable onedrive in the machine. Then please remove the onedrive folders from the users profiles. 