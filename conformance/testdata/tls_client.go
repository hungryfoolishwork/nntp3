// This standalone probe reads only a temporary test certificate and inherited sockets.
package main

import (
	"crypto/tls"
	"crypto/x509"
	"fmt"
	"io"
	"net"
	"os"
	"strconv"
	"time"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	group := tls.X25519MLKEM768
	switch os.Args[1] {
	case "X25519":
		group = tls.X25519
	case "X25519MLKEM768":
	default:
		panic("unexpected group")
	}
	pem, err := os.ReadFile("cert.pem")
	check(err)
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(pem) {
		panic("missing test certificate")
	}
	config := &tls.Config{
		MinVersion:         tls.VersionTLS13,
		MaxVersion:         tls.VersionTLS13,
		ServerName:         "board.example",
		RootCAs:            roots,
		CurvePreferences:   []tls.CurveID{group},
		ClientSessionCache: tls.NewLRUClientSessionCache(1),
	}
	for i, arg := range os.Args[2:] {
		fd, err := strconv.Atoi(arg)
		check(err)
		file := os.NewFile(uintptr(fd), "local pair")
		conn, err := net.FileConn(file)
		check(err)
		file.Close()
		check(conn.SetDeadline(time.Now().Add(5 * time.Second)))
		client := tls.Client(conn, config)
		if err := client.Handshake(); err != nil {
			conn.Close()
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		s := client.ConnectionState()
		if s.CurveID != group || s.DidResume != (i == 1) || len(s.VerifiedChains) == 0 {
			panic(fmt.Sprintf("unexpected handshake group=%v resumed=%t", s.CurveID, s.DidResume))
		}
		// Reading the marker also processes the session ticket for the next connection.
		var marker [2]byte
		_, err = io.ReadFull(client, marker[:])
		check(err)
		if string(marker[:]) != "ok" {
			panic("missing handshake confirmation")
		}
		fmt.Printf("group=%v resumed=%t certificate=%v\n", s.CurveID, s.DidResume, s.PeerCertificates[0].SignatureAlgorithm)
		conn.Close()
	}
}
