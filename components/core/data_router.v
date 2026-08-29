// Fixed service router.
// The default build supports 256 slots.
// Service ID is used directly as the slot index.
// The router accepts one outstanding service request at a time. A request CS
// returns an ACK frame first; the service response is stored in a mailbox and
// returned by a later poll CS.
module data_router
#(
    parameter integer NUM_SLOTS = 256
)
(
    input  wire                         clk,
    input  wire                         rst_n,

    // Valid slot mask. req_service_id is used directly as the slot index.
    input  wire [NUM_SLOTS-1:0]         slot_service_valid,

    // Request from protocol_parse.
    input  wire                         req_valid,
    output wire                         req_ready,
    input  wire [7:0]                  req_service_id,
    input  wire [3:0]                  req_msg_type,
    input  wire [31:0]                 req_payload,

    // Response into protocol_parse.
    output wire                        tx_frame_valid,
    input  wire                        tx_frame_ready,
    output wire [7:0]                  tx_server_id,
    output wire [31:0]                 tx_payload,
    output wire [3:0]                  tx_msg_type,

    // One-hot request fanout.
    output reg  [NUM_SLOTS-1:0]         slot_req_valid,
    output reg  [NUM_SLOTS*4-1:0]       slot_req_msg_type,
    output reg  [NUM_SLOTS*32-1:0]      slot_req_payload,

    // One-hot response fanin.
    input  wire [NUM_SLOTS-1:0]         slot_rsp_valid,
    input  wire [NUM_SLOTS*4-1:0]       slot_rsp_msg_type,
    input  wire [NUM_SLOTS*32-1:0]      slot_rsp_payload,

    // Debug.
    output wire                        router_busy,
    output reg                         router_error,
    output reg                         dbg_req_fire,
    output reg [7:0]                   dbg_req_slot,
    output reg                         dbg_rsp_fire,
    output reg [7:0]                   dbg_rsp_slot
);

function integer clog2;
    input integer value;
    integer tmp;
    begin
        tmp = value - 1;
        for(clog2 = 0; tmp > 0; clog2 = clog2 + 1)
            tmp = tmp >> 1;
        if(clog2 == 0)
            clog2 = 1;
    end
endfunction

localparam integer SLOT_BITS = clog2(NUM_SLOTS);
localparam [3:0] MSG_REQUEST  = 4'h0;
localparam [3:0] MSG_RESPONSE = 4'h1;
localparam [3:0] MSG_ERROR    = 4'h3;
localparam [3:0] MSG_POLL     = 4'h4;
localparam [31:0] ERR_INVALID_SERVICE = 32'h0000_0001;
localparam [31:0] ERR_BAD_TYPE        = 32'h0000_0002;
localparam [31:0] ERR_BUSY            = 32'h0000_0003;

reg                     request_active;
reg                     response_ready;
reg [SLOT_BITS-1:0]     active_slot;
reg [7:0]               active_service_id;
reg [3:0]               mailbox_msg_type;
reg [31:0]              mailbox_payload;

reg                     out_pending;
reg [7:0]               out_server_id;
reg [3:0]               out_msg_type;
reg [31:0]              out_payload;

reg                     service_match;
reg [SLOT_BITS-1:0]     req_slot;
reg [3:0]               selected_rsp_msg_type;
reg [31:0]              selected_rsp_payload;

always @*
begin
    service_match = 1'b0;
    req_slot      = req_service_id[SLOT_BITS-1:0];

    if({24'd0, req_service_id} < NUM_SLOTS)
    begin
        service_match = slot_service_valid[req_slot];
    end
end

always @*
begin
    selected_rsp_msg_type = slot_rsp_msg_type[(active_slot*4) +: 4];
    selected_rsp_payload  = slot_rsp_payload[(active_slot*32) +: 32];
end

assign req_ready      = !out_pending;
assign tx_frame_valid = out_pending;
assign tx_server_id   = out_server_id;
assign tx_payload     = out_payload;
assign tx_msg_type    = out_msg_type;
assign router_busy    = request_active || response_ready || out_pending;

always @(posedge clk or negedge rst_n)
begin
    if(!rst_n)
    begin
        request_active   <= 1'b0;
        response_ready   <= 1'b0;
        active_slot      <= {SLOT_BITS{1'b0}};
        active_service_id <= 8'h00;
        mailbox_msg_type <= 4'h0;
        mailbox_payload  <= 32'h0000_0000;
        out_pending      <= 1'b0;
        out_server_id    <= 8'h00;
        out_msg_type     <= 4'h0;
        out_payload      <= 32'h0000_0000;
        slot_req_valid   <= {NUM_SLOTS{1'b0}};
        slot_req_msg_type <= {NUM_SLOTS*4{1'b0}};
        slot_req_payload <= {NUM_SLOTS*32{1'b0}};
        router_error     <= 1'b0;
        dbg_req_fire     <= 1'b0;
        dbg_req_slot     <= 8'h00;
        dbg_rsp_fire     <= 1'b0;
        dbg_rsp_slot     <= 8'h00;
    end
    else
    begin
        slot_req_valid    <= {NUM_SLOTS{1'b0}};
        slot_req_msg_type <= {NUM_SLOTS*4{1'b0}};
        slot_req_payload  <= {NUM_SLOTS*32{1'b0}};
        router_error      <= 1'b0;
        dbg_req_fire      <= 1'b0;
        dbg_req_slot      <= 8'h00;
        dbg_rsp_fire      <= 1'b0;
        dbg_rsp_slot      <= 8'h00;

        if(out_pending && tx_frame_ready)
        begin
            out_pending <= 1'b0;
        end

        if(request_active && slot_rsp_valid[active_slot])
        begin
            request_active  <= 1'b0;
            response_ready  <= 1'b1;
            mailbox_msg_type <= selected_rsp_msg_type;
            mailbox_payload <= selected_rsp_payload;
            dbg_rsp_fire    <= 1'b1;
            dbg_rsp_slot    <= active_slot;
        end

        if(req_valid && req_ready)
        begin
            if(req_msg_type == MSG_REQUEST)
            begin
                if(request_active || response_ready)
                begin
                    router_error  <= 1'b1;
                    out_pending   <= 1'b1;
                    out_server_id <= req_service_id;
                    out_msg_type  <= MSG_ERROR;
                    out_payload   <= ERR_BUSY;
                end
                else if(service_match)
                begin
                    slot_req_valid[req_slot] <= 1'b1;
                    slot_req_msg_type[(req_slot*4) +: 4] <= req_msg_type;
                    slot_req_payload[(req_slot*32) +: 32] <= req_payload;
                    request_active  <= 1'b1;
                    active_slot     <= req_slot;
                    active_service_id <= req_service_id;
                    out_pending     <= 1'b1;
                    out_server_id   <= req_service_id;
                    out_msg_type    <= MSG_RESPONSE;
                    out_payload     <= 32'h0000_0000;
                    dbg_req_fire    <= 1'b1;
                    dbg_req_slot    <= req_slot;
                end
                else
                begin
                    router_error  <= 1'b1;
                    out_pending   <= 1'b1;
                    out_server_id <= req_service_id;
                    out_msg_type  <= MSG_ERROR;
                    out_payload   <= ERR_INVALID_SERVICE;
                end
            end
            else if(req_msg_type == MSG_POLL)
            begin
                if(response_ready && (req_service_id == active_service_id))
                begin
                    response_ready <= 1'b0;
                    out_pending    <= 1'b1;
                    out_server_id  <= active_service_id;
                    out_msg_type   <= mailbox_msg_type;
                    out_payload    <= mailbox_payload;
                end
                else
                begin
                    router_error  <= 1'b1;
                    out_pending   <= 1'b1;
                    out_server_id <= req_service_id;
                    out_msg_type  <= MSG_ERROR;
                    out_payload   <= ERR_BUSY;
                end
            end
            else
            begin
                router_error  <= 1'b1;
                out_pending   <= 1'b1;
                out_server_id <= req_service_id;
                out_msg_type  <= MSG_ERROR;
                out_payload   <= ERR_BAD_TYPE;
            end
        end
    end
end

endmodule
