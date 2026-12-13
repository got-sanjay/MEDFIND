-- Add patient delivery profiles and pickup/delivery order details to an existing Oracle database.
-- Safe to re-run; it does not drop application data.
SET FEEDBACK ON;
SET ECHO ON;

DECLARE
    column_count PLS_INTEGER;
    constraint_count PLS_INTEGER;
BEGIN
    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'USERS' AND column_name = 'ADDRESS_LINE1';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE users ADD (address_line1 VARCHAR2(255))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'USERS' AND column_name = 'ADDRESS_LINE2';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE users ADD (address_line2 VARCHAR2(255))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'USERS' AND column_name = 'CITY';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE users ADD (city VARCHAR2(100))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'USERS' AND column_name = 'STATE';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE users ADD (state VARCHAR2(100))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'USERS' AND column_name = 'POSTAL_CODE';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE users ADD (postal_code VARCHAR2(20))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'ORDERS' AND column_name = 'FULFILLMENT_TYPE';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE orders ADD (fulfillment_type VARCHAR2(20) DEFAULT ''PICKUP'' NOT NULL)';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'ORDERS' AND column_name = 'DELIVERY_RECIPIENT_NAME';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE orders ADD (delivery_recipient_name VARCHAR2(100))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'ORDERS' AND column_name = 'DELIVERY_RECIPIENT_PHONE';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE orders ADD (delivery_recipient_phone VARCHAR2(20))';
    END IF;

    SELECT COUNT(*) INTO column_count FROM user_tab_columns
    WHERE table_name = 'ORDERS' AND column_name = 'DELIVERY_ADDRESS';
    IF column_count = 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE orders ADD (delivery_address VARCHAR2(1000))';
    END IF;

    SELECT COUNT(*) INTO constraint_count FROM user_constraints
    WHERE table_name = 'ORDERS' AND constraint_name = 'CHK_ORDERS_STATUS';
    IF constraint_count > 0 THEN
        EXECUTE IMMEDIATE 'ALTER TABLE orders DROP CONSTRAINT chk_orders_status';
    END IF;
    EXECUTE IMMEDIATE q'[
        ALTER TABLE orders ADD CONSTRAINT chk_orders_status
        CHECK (order_status IN ('PLACED', 'READY_FOR_PICKUP', 'OUT_FOR_DELIVERY', 'COMPLETED', 'DELIVERED', 'CANCELLED'))
    ]';

    SELECT COUNT(*) INTO constraint_count FROM user_constraints
    WHERE table_name = 'ORDERS' AND constraint_name = 'CHK_ORDERS_FULFILLMENT';
    IF constraint_count = 0 THEN
        EXECUTE IMMEDIATE q'[
            ALTER TABLE orders ADD CONSTRAINT chk_orders_fulfillment
            CHECK (fulfillment_type IN ('PICKUP', 'DELIVERY'))
        ]';
    END IF;
END;
/

COMMIT;
