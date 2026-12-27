-- Run once as an owner of the schema, after the setup job. Replace the catalog and the three group names.
-- readers: people who ask questions. approvers: people who sign. runner: the identity that runs the checks job.
-- biometric_fatigue_logs holds made-up health data about operators. radio_communications holds made-up speech.
-- Nobody below gets those tables except the runner, which needs them for its checks.
USE CATALOG my_catalog;
USE SCHEMA mining_data;
GRANT USE CATALOG ON CATALOG my_catalog TO `readers`;
GRANT USE CATALOG ON CATALOG my_catalog TO `approvers`;
GRANT USE CATALOG ON CATALOG my_catalog TO `runner`;
GRANT USE SCHEMA ON SCHEMA mining_data TO `readers`;
GRANT USE SCHEMA ON SCHEMA mining_data TO `approvers`;
GRANT USE SCHEMA ON SCHEMA mining_data TO `runner`;
GRANT SELECT ON TABLE contract_metrics TO `readers`;
GRANT SELECT ON TABLE haul_facts TO `readers`;
GRANT SELECT ON TABLE haulage_metrics TO `readers`;
GRANT SELECT ON TABLE maintenance_metrics TO `readers`;
GRANT SELECT ON TABLE open_proposals TO `readers`;
GRANT SELECT ON TABLE plant_facts TO `readers`;
GRANT SELECT ON TABLE plant_metrics TO `readers`;
GRANT SELECT ON TABLE spend_facts TO `readers`;
GRANT SELECT ON TABLE work_order_facts TO `readers`;
GRANT EXECUTE ON FUNCTION grade_bias_by_rock TO `readers`;
GRANT SELECT ON TABLE open_proposals TO `approvers`;
GRANT SELECT ON TABLE check_results TO `approvers`;
GRANT SELECT, MODIFY ON TABLE decisions TO `approvers`;
GRANT SELECT ON SCHEMA mining_data TO `runner`;
GRANT MODIFY ON TABLE check_results TO `runner`;
GRANT MODIFY ON TABLE proposals TO `runner`;
-- The runner is never given MODIFY on decisions, so the job cannot approve its own proposal.
