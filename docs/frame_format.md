# SPI Frame Contract

PeriphX uses SPI Mode 0 and keeps CS asserted for one complete request and
response transaction. Frames are six bytes and use MSB-first byte order.

| Byte range | Length | Meaning |
| --- | ---: | --- |
| 0..5 | 6 | MCU request frame |
| 6 | 1 | SPI bridge-latency byte |
| 7..9 | 3 | `0xFF` alignment bytes serialized by `protocol_parse` |
| 10..15 | 6 | FPGA response frame |

The total transaction length is 16 bytes and the response offset is 10. The
bridge-latency byte exists because a response written in the system clock
domain cannot be visible in the SPI TX FIFO at the request's final byte
boundary. It is part of the transport contract, not part of either frame.

Each frame contains:

| Byte | Field |
| --- | --- |
| 0 | Service/server ID |
| 1..4 | 32-bit payload, most significant byte first |
| 5 | CRC4 in bits 7..4 and message type in bits 3..0 |

CRC4 uses polynomial `x^4 + x + 1`, seed 0, and MSB-first input order.

