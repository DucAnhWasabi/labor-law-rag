#!/bin/sh
# Inside the container: network, test ACME server, then the VM. Started by run.py.
#   192.168.77.1   this container: router, ACME server, DNS server of the ACME server
#   192.168.77.2   the VM ("the server")
#   192.168.77.11, .12   two "visitors"
set -e
modprobe kvm-amd 2>/dev/null || modprobe kvm-intel 2>/dev/null || true
[ -e /dev/kvm ] || mknod /dev/kvm c 10 232

ip link add br0 type bridge && ip link set br0 up
for ip in 1 11 12; do ip addr add 192.168.77.$ip/24 dev br0; done
ip tuntap add tap0 mode tap && ip link set tap0 master br0 up
sysctl -qw net.ipv4.ip_forward=1
iptables -t nat -A POSTROUTING -s 192.168.77.0/24 ! -d 192.168.77.0/24 -j MASQUERADE

mkdir -p /run/test && cd /run/test
[ -f /vm/id ] || ssh-keygen -q -t ed25519 -N '' -f /vm/id
# Pebble: Let's Encrypt's own small test server. Certificates live CERT_SECONDS, to see a renewal.
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=test-acme -keyout acme.key \
  -out acme.crt -addext 'subjectAltName=IP:192.168.77.1' 2>/dev/null
cat >pebble.json <<CONF
{"pebble": {"listenAddress": "192.168.77.1:14000", "managementListenAddress": "127.0.0.1:15000",
  "certificate": "acme.crt", "privateKey": "acme.key", "httpPort": 80, "tlsPort": 443,
  "profiles": {"default": {"description": "test", "validityPeriod": $CERT_SECONDS}}}}
CONF
challtestsrv -defaultIPv4 192.168.77.2 -defaultIPv6 "" -http01 "" -https01 "" -tlsalpn01 "" \
  -doh "" -dnsserver 127.0.0.1:8053 -management 127.0.0.1:8055 >dns.log 2>&1 &
PEBBLE_VA_NOSLEEP=1 pebble -config pebble.json -dnsserver 127.0.0.1:8053 >pebble.log 2>&1 &

if [ ! -f /vm/disk.qcow2 ]; then
  qemu-img create -q -f qcow2 -F qcow2 -b "/vm/$IMAGE" /vm/disk.qcow2 40G
fi
cat >user-data <<CONF
#cloud-config
ssh_authorized_keys: ["$(cat /vm/id.pub)"]
CONF
echo 'instance-id: test' >meta-data
cat >network <<CONF
version: 2
ethernets:
  nic: {match: {name: "e*"}, addresses: [192.168.77.2/24], nameservers: {addresses: [1.1.1.1, 8.8.8.8]},
        routes: [{to: default, via: 192.168.77.1}]}
CONF
cloud-localds -N network seed.img user-data meta-data
exec qemu-system-x86_64 -accel kvm -cpu host -smp "$CPUS" -m "$MEMORY_MB" -nographic \
  -drive file=/vm/disk.qcow2,if=virtio,cache=none,discard=unmap -drive file=seed.img,if=virtio,format=raw \
  -netdev tap,id=n,ifname=tap0,script=no,downscript=no -device virtio-net-pci,netdev=n \
  -device virtio-balloon-pci,free-page-reporting=on
