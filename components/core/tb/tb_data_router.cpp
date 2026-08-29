#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>

#include "Vdata_router.h"
#include "verilated.h"

static vluint64_t sim_time = 0;

static const uint8_t MSG_REQUEST = 0u;
static const uint8_t MSG_RESPONSE = 1u;
static const uint8_t MSG_ERROR = 3u;
static const uint8_t MSG_POLL = 4u;

static const uint32_t ERR_INVALID_SERVICE = 0x00000001u;
static const uint32_t ERR_BAD_TYPE = 0x00000002u;
static const uint32_t ERR_BUSY = 0x00000003u;

static const uint8_t TEST_SERVICE_ID = 1u;
static const uint32_t TEST_REQUEST_PAYLOAD = 0x12345678u;
static const uint32_t TEST_RESPONSE_PAYLOAD = 0xA5A55A5Au;

double sc_time_stamp()
{
    return static_cast<double>(sim_time);
}

struct Response {
    uint8_t valid;
    uint8_t server_id;
    uint8_t msg_type;
    uint32_t payload;
    uint64_t slot_req_valid_seen;
};

class RouterTb {
public:
    Vdata_router dut;

    RouterTb()
    {
        dut.clk = 0;
        dut.rst_n = 0;
        dut.slot_service_valid = 0;
        dut.req_valid = 0;
        dut.req_service_id = 0;
        dut.req_msg_type = 0;
        dut.req_payload = 0;
        dut.tx_frame_ready = 1;
        dut.slot_rsp_valid = 0;
        dut.slot_rsp_msg_type = 0;
        dut.slot_rsp_payload = 0;
    }

    void tick()
    {
        dut.clk = 0;
        dut.eval();
        sim_time++;
        dut.clk = 1;
        dut.eval();
        sim_time++;
    }

    void reset()
    {
        dut.slot_service_valid = 0;
        dut.req_valid = 0;
        dut.req_service_id = 0;
        dut.req_msg_type = 0;
        dut.req_payload = 0;
        dut.tx_frame_ready = 1;
        dut.slot_rsp_valid = 0;
        dut.slot_rsp_msg_type = 0;
        dut.slot_rsp_payload = 0;
        dut.rst_n = 0;
        for(int i = 0; i < 5; ++i) {
            tick();
        }
        dut.rst_n = 1;
        for(int i = 0; i < 3; ++i) {
            tick();
        }
    }

    void enable_service(uint8_t service_id)
    {
        uint64_t mask = 1ull << service_id;
        dut.slot_service_valid = mask;
    }

    Response send_frame(uint8_t service_id, uint8_t msg_type, uint32_t payload)
    {
        Response response = {0u, 0u, 0u, 0u, 0u};
        bool captured = false;

        dut.req_service_id = service_id;
        dut.req_msg_type = msg_type;
        dut.req_payload = payload;
        dut.req_valid = 1;
        tick();
        dut.req_valid = 0;

        for(int i = 0; (i < 8) && !captured; ++i) {
            dut.eval();
            response.slot_req_valid_seen |= static_cast<uint64_t>(dut.slot_req_valid);
            if(dut.tx_frame_valid != 0) {
                response.valid = 1u;
                response.server_id = static_cast<uint8_t>(dut.tx_server_id & 0xFFu);
                response.msg_type = static_cast<uint8_t>(dut.tx_msg_type & 0xFu);
                response.payload = static_cast<uint32_t>(dut.tx_payload);
                captured = true;
            }
            tick();
        }
        return response;
    }

    void provide_service_response(uint8_t service_id, uint8_t msg_type, uint32_t payload)
    {
        uint64_t valid_mask = 1ull << service_id;
        uint64_t msg_mask = static_cast<uint64_t>(msg_type & 0xFu) << (service_id * 4u);
        uint64_t payload_mask = static_cast<uint64_t>(payload) << (service_id * 32u);

        dut.slot_rsp_valid = valid_mask;
        dut.slot_rsp_msg_type = msg_mask;
        dut.slot_rsp_payload = payload_mask;
        tick();
        dut.slot_rsp_valid = 0;
        tick();
    }

    void expect(bool condition, const std::string &message)
    {
        if(!condition) {
            throw std::runtime_error(message);
        }
    }
};

static void test_submit_ack_poll_busy_and_ready(RouterTb &tb)
{
    tb.reset();
    tb.enable_service(TEST_SERVICE_ID);

    Response ack = tb.send_frame(TEST_SERVICE_ID, MSG_REQUEST, TEST_REQUEST_PAYLOAD);
    tb.expect(ack.valid == 1u, "submit ack missing");
    tb.expect(ack.server_id == TEST_SERVICE_ID, "submit ack service mismatch");
    tb.expect(ack.msg_type == MSG_RESPONSE, "submit should return standard response ack");
    tb.expect(ack.payload == 0u, "submit ack payload should be zero");
    tb.expect((ack.slot_req_valid_seen & (1u << TEST_SERVICE_ID)) != 0u, "service request not fired");

    Response busy = tb.send_frame(TEST_SERVICE_ID, MSG_POLL, 0u);
    tb.expect(busy.valid == 1u, "busy poll response missing");
    tb.expect(busy.msg_type == MSG_ERROR, "busy poll should return error frame");
    tb.expect(busy.payload == ERR_BUSY, "busy poll error payload mismatch");

    tb.provide_service_response(TEST_SERVICE_ID, MSG_RESPONSE, TEST_RESPONSE_PAYLOAD);

    Response ready = tb.send_frame(TEST_SERVICE_ID, MSG_POLL, 0u);
    tb.expect(ready.valid == 1u, "ready poll response missing");
    tb.expect(ready.server_id == TEST_SERVICE_ID, "ready poll service mismatch");
    tb.expect(ready.msg_type == MSG_RESPONSE, "ready poll should return service response type");
    tb.expect(ready.payload == TEST_RESPONSE_PAYLOAD, "ready poll payload mismatch");

    Response empty = tb.send_frame(TEST_SERVICE_ID, MSG_POLL, 0u);
    tb.expect(empty.valid == 1u, "empty poll response missing");
    tb.expect(empty.msg_type == MSG_ERROR, "empty poll should return error frame");
    tb.expect(empty.payload == ERR_BUSY, "empty poll should return busy");
}

static void test_new_request_rejected_while_active(RouterTb &tb)
{
    tb.reset();
    tb.enable_service(TEST_SERVICE_ID);

    Response ack = tb.send_frame(TEST_SERVICE_ID, MSG_REQUEST, TEST_REQUEST_PAYLOAD);
    tb.expect(ack.msg_type == MSG_RESPONSE, "initial submit should ack");

    Response busy = tb.send_frame(TEST_SERVICE_ID, MSG_REQUEST, 0x11111111u);
    tb.expect(busy.valid == 1u, "busy request response missing");
    tb.expect(busy.msg_type == MSG_ERROR, "new request while active should be error");
    tb.expect(busy.payload == ERR_BUSY, "new request while active should return busy");
}

static void test_invalid_service_and_bad_type(RouterTb &tb)
{
    tb.reset();
    tb.enable_service(TEST_SERVICE_ID);

    Response invalid_service = tb.send_frame(3u, MSG_REQUEST, 0u);
    tb.expect(invalid_service.valid == 1u, "invalid service response missing");
    tb.expect(invalid_service.msg_type == MSG_ERROR, "invalid service should be error");
    tb.expect(invalid_service.payload == ERR_INVALID_SERVICE, "invalid service payload mismatch");

    Response bad_type = tb.send_frame(TEST_SERVICE_ID, 7u, 0u);
    tb.expect(bad_type.valid == 1u, "bad type response missing");
    tb.expect(bad_type.msg_type == MSG_ERROR, "bad type should be error");
    tb.expect(bad_type.payload == ERR_BAD_TYPE, "bad type payload mismatch");
}

int main(int argc, char **argv)
{
    Verilated::commandArgs(argc, argv);

    int result = 0;
    RouterTb tb;
    try {
        test_submit_ack_poll_busy_and_ready(tb);
        test_new_request_rejected_while_active(tb);
        test_invalid_service_and_bad_type(tb);
        std::cout << "PASS: data_router submit/poll tests" << std::endl;
    } catch(const std::exception &exc) {
        std::cerr << "FAIL: " << exc.what() << std::endl;
        result = 1;
    }

    return result;
}
