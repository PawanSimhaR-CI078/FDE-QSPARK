# Application Deployment Guide

Docker on the shared VM: steps and port allocation for all 18 applications

Read section 2 first: every application has its own VM port, and using another one breaks someone else's deployment.

## 1. What you need to do

Each application is built as a Docker image on your own PC, copied to the VM and started as a container. The container always listens on port 8080 inside. What differs per application is the port on the VM, which is fixed in the table below.

Find your application in section 2 and note your port, container name and env file name.

Make your app listen on port 8080 inside the container (or on the PORT environment variable, defaulting to 8080).

Follow section 4 to build, copy and start it.

Check it with section 5 and tell the VM owner when it runs.

## 2. Port allocation

Proposed allocation: application N uses VM port 8100 + N, except application 10 (Event Ticketing & Venue Seating), which uses VM port 8080, and application 17 (Online Pharmacy Order), which uses VM port 8081. The VM owner must confirm that 8080, 8081, 8101 to 8109, 8111 to 8116 and 8118 are free on the VM before anyone deploys. Your own row is the only one you may use.

| No. | Application | Name for container, image and env file | VM port | Port mapping to use |
|---|---|---|---|---|
| 1 | Railway Ticket Booking Platform | railway-ticket-booking | 8101 | 127.0.0.1:8101:8080 |
| 2 | Flight Booking Platform | flight-booking | 8102 | 127.0.0.1:8102:8080 |
| 3 | Hotel Room Reservation System | hotel-reservation | 8103 | 127.0.0.1:8103:8080 |
| 4 | Bus Ticket Booking | bus-ticket-booking | 8104 | 127.0.0.1:8104:8080 |
| 5 | Movie Ticket Booking | movie-ticket-booking | 8105 | 127.0.0.1:8105:8080 |
| 6 | Cab / Ride Booking | cab-ride-booking | 8106 | 127.0.0.1:8106:8080 |
| 7 | Food Ordering & Delivery | food-delivery | 8107 | 127.0.0.1:8107:8080 |
| 8 | Hospital OPD Appointment Booking | hospital-opd | 8083 | 127.0.0.1:8108:8080 |
| 9 | Car Rental Platform | car-rental | 8085 | 127.0.0.1:8109:8080 |
| 10 | Event Ticketing & Venue Seating | event-ticketing | 8080 | 127.0.0.1:8080:8080 |
| 11 | Parking Slot Booking | parking-booking | 8111 | 127.0.0.1:8111:8080 |
| 12 | Co-working / Meeting Room Booking | coworking-booking | 8082 | 127.0.0.1:8112:8080 |
| 13 | Library Management System | library-management | 8084 | 127.0.0.1:8113:8080 |
| 14 | Online Grocery Store | grocery-store | 8114 | 127.0.0.1:8114:8080 |
| 15 | Gym / Fitness Class Scheduling | gym-scheduling | 8115 | 127.0.0.1:8115:8080 |
| 16 | Courier / Parcel Pickup & Tracking | courier-tracking | 8116 | 127.0.0.1:8116:8080 |
| 17 | Online Pharmacy Order | online-pharmacy | 8081 | 127.0.0.1:8081:8080 |
| 18 | School Admission & Fee Portal | school-portal | 8118 | 127.0.0.1:8118:8080 |

Row 17 (highlighted) is Online Pharmacy Order. Replace the name and port with your own row when you follow the steps.

## 3. Rules that prevent clashes

- Use only your own VM port. Never reuse another application's port.
- VM port 8080 is reserved for Event Ticketing & Venue Seating (application 10) only.
- The port inside the container is always 8080 for every application. Do not change it, and do not make your app listen on your VM port. Only the VM side of the mapping changes.
- Always write the mapping as `127.0.0.1:<your port>:8080`. Without `127.0.0.1`, Docker opens the port to the whole network and bypasses the firewall rules.
- Container name, image name and env file all use the same name from the table. Docker refuses a second container with the same name, and a shared env file would mix settings between applications.
- Keep secrets out of the image. Do not put passwords, tokens or keys in the Dockerfile, in build arguments or in a copied .env file. Pass them at start-up with an env file on the VM.
- **SSH key location** – the private key (`ssh-key-2026-11-30.key`) lives in the `vm-ssh-keys@30-11-26` subfolder, not the project root: `C:\\Users\\PawanSimha\\Conneqtion\\Internship\\FDE - Projects\\QSPARK - Parking Management System\\vm-ssh-keys@30-11-26\\ssh-key-2026-11-30.key`. When running `scp` from Windows, either `cd` into that folder first or use the full quoted path as in the one‑liner above.
- Users reach each application through one reverse proxy (nginx or Caddy) on the VM, with its own host name per application. Only ports 80 and 443 are opened to the network.

### 4.1 Folder organization (on the VM)

Before starting the container, create a dedicated folder for your application – this keeps the tar archive and the env file together and avoids putting the tar at the VM root.

```bash
# Example for application 17 (online‑pharmacy):
mkdir -p /home/<user>/online-pharmacy
```

Place the `.tar` file and the `.env` file inside this folder:

```
/home/<user>/online-pharmacy/
├─ online-pharmacy_1.0.0.tar
└─ online-pharmacy.env   (chmod 600)
```

When you run `docker load` and `docker run` in the later steps, reference the full path inside the folder (e.g. `docker load -i /home/<user>/online-pharmacy/online-pharmacy_1.0.0.tar`). This practice is repeated for every application and helps the VM owner keep the environment tidy.

## 4. Deployment steps

Example values for application 17 (Online Pharmacy Order): name online-pharmacy, VM port 8081, version 1.0.0. Replace `<user>`, `<vm-ip>` and the key path with the values the VM owner gives you.

### 4.1 On your Windows PC

1. The VM has an AMD (x86_64) CPU, so build for linux/amd64:

   ```
   docker build --platform linux/amd64 -t online-pharmacy:1.0.0 .
   ```

2. Save the image to a file:

   ```
   docker save -o online-pharmacy_1.0.0.tar online-pharmacy:1.0.0
   ```

   Do not pipe docker save through gzip in Windows PowerShell, because PowerShell corrupts binary data in a pipe. To shrink the file, compress the finished .tar with 7-Zip or gzip. docker load reads compressed files too.

3. Copy it to the VM:

   ```
   scp -i C:\path\to\key.pem online-pharmacy_1.0.0.tar <user>@<vm-ip>:/home/<user>/
   ```

4. Connect to the VM:

   ```
   ssh -i C:\path\to\key.pem <user>@<vm-ip>
   ```

### 4.2 On the VM

0. One-time check that the CPU type is x86_64 (uname -m must print x86_64) and that your port is free (the second command must print nothing):

   ```
   uname -m
   ss -tulpn | grep :8081
   ```

1. Create your env file with your application's settings, and lock it down. It stays on the VM and is never copied into the image:

   ```
   nano /home/<user>/online-pharmacy.env
   chmod 600 /home/<user>/online-pharmacy.env
   ```

2. Load the image:

   ```
   docker load -i online-pharmacy_1.0.0.tar
   ```

3. Start the container. Write it exactly like this, with nothing after the backslashes:

   ```
   docker run -d \
     --name online-pharmacy \
     --restart unless-stopped \
     --env-file /home/<user>/online-pharmacy.env \
     -p 127.0.0.1:8081:8080 \
     online-pharmacy:1.0.0
   ```

   If a line fails with a command not found message, there are extra spaces after a backslash. A backslash must be the very last character on its line. If docker says permission denied, add sudo in front of docker.

   Your own application: replace online-pharmacy with your name and 8081 with your port from section 2 everywhere in steps 0 to 3.

## 5. Check that it works

```
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker logs --tail 50 online-pharmacy
curl -i http://127.0.0.1:8081/
```

- `docker ps` must show `127.0.0.1:8081->8080/tcp` for your container and no other port.
- The logs must show your app starting, with no repeated errors. Do not paste the logs into a ticket or chat if they contain settings or secrets.
- `curl` must return your application's page or its health response.

Before the reverse proxy exists, you can test from your PC through a tunnel, which opens nothing to the network:

```
ssh -i C:\path\to\key.pem -L 8081:127.0.0.1:8081 <user>@<vm-ip>
```

then open `http://localhost:8081` on your PC.

## 6. Updating and rolling back

Build the new version with a new tag, for example 1.0.1, and copy it as in section 4.1.

On the VM:

```
docker load -i <new file>
docker stop online-pharmacy
docker rm online-pharmacy
```

Run the same docker run command with the new tag (online-pharmacy:1.0.1).

To roll back, stop and remove the container and run the command again with the previous tag. Keep the previous tar file until the new version is confirmed.

## 7. Common problems

| What you see | Cause | Fix |
|---|---|---|
| exec format error | Image built for the wrong CPU type | Rebuild with `--platform linux/amd64` |
| port is already allocated, or address already in use | Another application uses your VM port | Check `ss -tulpn` and the table. Never switch to someone else's port |
| container name is already in use | An old container has the same name | `docker rm -f <name>`, then run again |
| Command not found after a docker run line | Extra spaces after a backslash | Remove the spaces so the backslash ends the line |
| Page works on the VM but not from your PC | Port is bound to 127.0.0.1, which is correct | Use the SSH tunnel, or the reverse proxy host name |
| Container exits straight away | App crashed or a setting is missing | `docker logs <name>`. Check the env file names and values |
| permission denied on the docker socket | Your user is not in the docker group | Use sudo, or ask the VM owner to add you to the group |

## 8. Before sending this guide

Fill in these values, or remove the lines that do not apply:

| Item | Value |
|---|---|
| VM address and login user | `<vm-ip>`, `<user>` (UPDATE) |
| Key file handling | UPDATE: who gives each team the key, and how |
| Port range confirmed free by the VM owner | UPDATE: yes or no, date |
| Reverse proxy and host name pattern | UPDATE, for example `<name>.<domain>` |
| Memory limit per container | UPDATE, for example `--memory 256m` |
| Contact for problems | UPDATE |

