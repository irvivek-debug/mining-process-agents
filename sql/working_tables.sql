-- What the checks found, what waits for a person, and what that person decided.
CREATE TABLE IF NOT EXISTS check_results (
  run_id STRING, check_id STRING, area STRING, owner_role STRING, question STRING, run_at TIMESTAMP,
  status STRING, row_count INT, facts STRING, summary STRING, summary_source STRING, caution STRING, error STRING);
CREATE TABLE IF NOT EXISTS proposals (
  proposal_id STRING, run_id STRING, check_id STRING, owner_role STRING, action STRING, evidence STRING,
  row_count INT, created_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS decisions (
  proposal_id STRING, decision STRING, reason STRING, decided_by STRING, decided_at TIMESTAMP);
CREATE OR REPLACE VIEW open_proposals AS
  SELECT p.* FROM proposals p LEFT ANTI JOIN decisions d ON d.proposal_id = p.proposal_id;
