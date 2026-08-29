# @brief 协议常量模块，集中定义生成 SDK 和 RTL 时共用的帧字段常量。
# @date 2026-07-28
# @author hzguo


FRAME_LEN = 6

# The SPI bridge emits one idle byte before data written by protocol_parse can
# cross into the SPI clock domain. protocol_parse then serializes three 0xFF
# alignment bytes. TURNAROUND_LEN is the total on-wire gap seen by the MCU.
BRIDGE_LATENCY_LEN = 1
SERIALIZED_TURNAROUND_LEN = 3
TURNAROUND_LEN = BRIDGE_LATENCY_LEN + SERIALIZED_TURNAROUND_LEN
TURNAROUND_BYTE = 0xFF
REQUEST_MSG_TYPE = 0x0
RESPONSE_MSG_TYPE = 0x1
EVENT_MSG_TYPE = 0x2
ERROR_MSG_TYPE = 0x3
POLL_MSG_TYPE = 0x4
ERR_INVALID_SERVICE = 0x0000_0001
ERR_BAD_TYPE = 0x0000_0002
ERR_BUSY = 0x0000_0003
