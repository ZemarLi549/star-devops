// =====================================================================
// Nacos 自动注册 demo（Go）
//
// 用官方 SDK：github.com/nacos-group/nacos-sdk-go/v2
//
// 跑法：
//   cd scripts/nacos/demos/go-register
//   go mod tidy
//   NACOS_SERVER_ADDR=192.168.32.128:8848 go run . -name go-demo -port 9999
//
// 验证：
//   curl 'http://127.0.0.1:8848/nacos/v1/ns/instance/list?serviceName=go-demo&groupName=DEFAULT_GROUP&namespaceId=st-observable'
// =====================================================================
package main

import (
	"flag"
	"log"
	"net"
	"os"
	"os/signal"
	"syscall"

	"github.com/nacos-group/nacos-sdk-go/v2/clients"
	"github.com/nacos-group/nacos-sdk-go/v2/common/constant"
	"github.com/nacos-group/nacos-sdk-go/v2/vo"
)

func main() {
	name := flag.String("name", "go-demo", "服务名（Nacos 里的 serviceName）")
	port := flag.Uint64("port", 9999, "服务端口")
	ip := flag.String("ip", "", "注册 IP（留空=自动取本机出口地址）")
	flag.Parse()

	serverAddr := getenv("NACOS_SERVER_ADDR", "192.168.32.128:8848")
	namespace := getenv("NACOS_NAMESPACE", "st-observable")
	group := getenv("NACOS_REGISTRY_GROUP", "DEFAULT_GROUP")

	host, portNum := splitHostPort(serverAddr)
	clientConfig := constant.ClientConfig{
		NamespaceId:         namespace,
		TimeoutMs:           5000,
		NotLoadCacheAtStart: true,
		LogLevel:            "warn",
	}
	serverConfigs := []constant.ServerConfig{
		{IpAddr: host, Port: portNum, ContextPath: "/nacos"},
	}

	// NamingClient 自带心跳线程：注册成功后每 5s 续约一次，
	// 15s 收不到心跳 Nacos 就会把实例摘掉（临时实例 ephemeral=true）
	namingClient, err := clients.NewNamingClient(vo.NacosClientParam{ClientConfig: &clientConfig, ServerConfigs: serverConfigs})
	if err != nil {
		log.Fatalf("创建 naming client 失败: %v", err)
	}
	defer namingClient.CloseClient()

	instanceIP := *ip
	if instanceIP == "" {
		instanceIP = localIP(host)
	}

	instance := vo.RegisterInstanceParam{
		Ip:          instanceIP,
		Port:        *port,
		ServiceName: *name,
		GroupName:   group,
		ClusterName: "DEFAULT",
		// ⚠️ Nacos 3.x 已经不再支持「持久实例」（ephemeral=false）：
		//    注册接口会返回成功，但实例列表里查不到（踩过）。
		//    临时实例靠心跳续约：5s 一次，15s 收不到就被摘掉。
		Ephemeral: true,
		Weight:    1,
		Enable:    true,
		Healthy:   true,
	}
	if ok, err := namingClient.RegisterInstance(instance); err != nil || !ok {
		log.Fatalf("注册失败: %v (ok=%v)", err, ok)
	}
	log.Printf("已注册到 Nacos: %s:%d group=%s namespace=%s", instanceIP, *port, group, namespace)

	// 退出时注销（临时实例不注销也会在 15s 后过期，但注销更干净）
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop

	if _, err := namingClient.DeregisterInstance(vo.DeregisterInstanceParam{
		Ip:          instanceIP,
		Port:        *port,
		ServiceName: *name,
		GroupName:   group,
	}); err != nil {
		log.Printf("注销失败: %v", err)
	}
	log.Println("已从 Nacos 注销")
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func splitHostPort(addr string) (string, uint64) {
	host, portStr, err := net.SplitHostPort(addr)
	if err != nil {
		return addr, 8848
	}
	var p uint64
	for _, c := range portStr {
		if c < '0' || c > '9' {
			return host, 8848
		}
		p = p*10 + uint64(c-'0')
	}
	if p == 0 {
		p = 8848
	}
	return host, p
}

// localIP 取本机对外 IP（UDP 连一下 Nacos，不发包）
func localIP(host string) string {
	conn, err := net.Dial("udp", net.JoinHostPort(host, "9"))
	if err != nil {
		return "127.0.0.1"
	}
	defer conn.Close()
	return conn.LocalAddr().(*net.UDPAddr).IP.String()
}
