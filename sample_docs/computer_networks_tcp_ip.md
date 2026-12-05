# Module 2: Computer Networks - The TCP/IP Model (Lecture Notes)

Prepared as sample course material for the Study Material & Quiz Generator (Priyanshi Raj).

## 1. Layered models

A protocol is a set of rules that devices follow to exchange data over a network. Networks are designed in layers so that each layer solves one problem and offers a service to the layer above it. The TCP/IP model is the four-layer model used by the Internet. Its layers, from top to bottom, are the Application layer, the Transport layer, the Internet layer and the Link layer. The OSI model is a seven-layer reference model that is mainly used for teaching and for describing network functions.

## 2. Encapsulation

Encapsulation is the process of adding a header to data as it moves down the layers before it is sent. At the Transport layer the unit of data is called a segment. At the Internet layer the unit of data is called a packet. At the Link layer the unit of data is called a frame. The receiving computer removes the headers in reverse order, which is called decapsulation.

## 3. The Internet layer and IP

The Internet Protocol (IP) is the protocol that addresses and routes packets between networks. An IP address is a numerical label that identifies a device on a network. An IPv4 address is 32 bits long and is usually written as four decimal numbers separated by dots, for example 192.168.1.10. An IPv6 address is 128 bits long and is written in hexadecimal. A router is a device that forwards packets between different networks using a routing table. IP is a best-effort protocol: it does not guarantee that packets arrive, arrive once, or arrive in order.

## 4. The Transport layer: TCP and UDP

TCP is a connection-oriented transport protocol that provides reliable, ordered delivery of a stream of bytes. Before data is sent, TCP sets up a connection with a three-way handshake. The three-way handshake is the exchange of SYN, SYN-ACK and ACK messages that opens a TCP connection. TCP numbers every byte with a sequence number, and the receiver sends acknowledgements. If an acknowledgement does not arrive before a timer expires, the sender retransmits the data.

Flow control is the mechanism that stops a fast sender from overwhelming a slow receiver. TCP does flow control with a sliding window, in which the receiver advertises how many bytes it can still accept. Congestion control is the mechanism that slows the sender down when the network itself is overloaded. TCP congestion control starts with slow start, in which the congestion window doubles every round-trip time until a threshold is reached.

UDP is a connectionless transport protocol that sends independent datagrams without guaranteeing delivery or order. UDP has a small eight-byte header and no handshake, so it has lower delay than TCP. UDP is used by applications such as online games, voice calls, video streaming and DNS lookups, where speed matters more than perfect reliability.

A port number is a 16-bit number that identifies a specific process or service on a host. For example, HTTPS normally uses port 443, HTTP uses port 80 and DNS uses port 53. A socket is the combination of an IP address and a port number.

## 5. The Application layer

The Application layer contains the protocols that applications use directly. DNS is the protocol that translates human-readable domain names into IP addresses. HTTP is the protocol used by web browsers to request web pages from web servers. HTTPS is HTTP sent over an encrypted TLS connection. SMTP is the protocol used to send email between mail servers.

## 6. Summary

Each layer of the TCP/IP model adds its own header. IP moves packets between networks without guarantees, TCP adds reliability, ordering, flow control and congestion control on top of IP, and UDP offers a fast but unreliable alternative.
