-- Run this yourself in the SQL editor, so the decision is saved under your own name.
-- decision is APPROVED or REJECTED. Nothing is sent to any other system.
INSERT INTO IDENTIFIER(:catalog || '.' || :schema || '.decisions')
SELECT p.proposal_id, upper(:decision), :reason, current_user(), current_timestamp()
FROM IDENTIFIER(:catalog || '.' || :schema || '.open_proposals') p
WHERE p.proposal_id = :proposal_id
  AND upper(:decision) IN ('APPROVED', 'REJECTED')
  AND length(trim(:reason)) > 0;
