CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requester_email VARCHAR(255) NOT NULL,
    addressee_email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_different_emails CHECK (requester_email <> addressee_email),
    CONSTRAINT uq_relationship_emails UNIQUE (requester_email, addressee_email)
);

CREATE INDEX IF NOT EXISTS idx_relationships_requester_email ON relationships(requester_email, status);
CREATE INDEX IF NOT EXISTS idx_relationships_addressee_email ON relationships(addressee_email, status);