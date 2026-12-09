# Graph Report - TeamOSTemplate  (2026-12-09)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 848 nodes · 1006 edges · 76 communities (53 shown, 23 thin omitted)
- Extraction: 87% EXTRACTED · 11% INFERRED · 2% AMBIGUOUS · INFERRED: 111 edges (avg confidence: 0.76)
- Token cost: 49,971 input · 1,192 output

## Graph Freshness
- Built from commit: `16973336`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Product OS Architecture ADRs
- Version History Planning
- Feature Artifact Folders A
- Lovable and PandaDoc Pricing
- Custom Domains Analytics
- Community Marketplace Analytics
- Feature Artifact Folders B
- Credit Usage Analytics
- Global Search Analytics
- Business Info and Personas
- Feature Artifact Folders C
- Customer Account Contexts
- Feature Artifact Folders D
- Axiom and Crestview Follow-ups
- AI Extraction Quality
- Dropbox Sign and v0 Pricing
- Feature Artifact Folders E
- Feature Intake Workflow
- Pilot Customers and OKRs
- Ironclad and Replit Pricing
- Version History Metrics
- Reference Definitions
- Sprint Planning Decisions
- Metric Watch Config
- Collaboration and Workspaces
- Bi-Weekly Review March 4
- Customer Onboarding Process
- Meetings and SSO
- Bi-Weekly Update Workflow
- Volta Energy Account
- Credit Transactions Schema
- Domain Certificates Schema
- Project Generations Schema
- Project Versions Schema
- Published Templates Schema
- Search Events Schema
- Template Forks Schema
- Platform and Publishing Context
- Deployments Schema
- Organizations Schema
- Projects Schema
- Subscriptions Schema
- Users Schema
- Team Onboarding Guides
- Credit Usage Dashboard Plan
- Community Marketplace Feature
- Bolt.new Pricing Screenshots
- Progressive Disclosure Design
- Stackline Account
- Volta Call March 24
- One-Click Publish Launch
- Team Workspaces RFC
- Sales Enablement Index
- Credit Usage Experiments
- Custom Domains Experiments
- Marketplace and Version Dashboards
- Search Dashboards and Experiments
- Data Catalog Tables
- Workflow Suggestion Bugs
- Suggestion Engine Plan
- Real-Time Collaboration Plan
- Figma Annual Pricing Screenshots
- Replit Yearly Pricing Screenshots
- Replit Pro Plan
- Password-Protected Preview Bug
- Collaborator Cursor Drift Bug
- Safari Template Preview Bug
- Figma Monthly Pricing Screenshot
- Figma Annual Cropped Screenshot
- Figma Starter Tier Screenshot
- Figma Organization Tier Screenshot
- Replit Core Tier Screenshot
- Bi-Weekly Update Spec

## God Nodes (most connected - your core abstractions)
1. `Product Loop` - 18 edges
2. `README.md (AI-Native Product OS)` - 17 edges
3. `custom-domains` - 14 edges
4. `project-search` - 14 edges
5. `community-marketplace` - 14 edges
6. `version-history` - 14 edges
7. `credit-usage-dashboard` - 14 edges
8. `tables` - 13 edges
9. `PandaDoc Pricing Model and Tiers` - 12 edges
10. `Dropbox Sign Pricing Analysis` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Bolt pricing page full-page screenshot, monthly billing, with FAQ` --semantically_similar_to--> `DocuSign pricing analysis`  [AMBIGUOUS] [semantically similar]
  product-development/product/competitive-research/competitors/docusign/images/pricing-monthly.png → product-development/product/competitive-research/competitors/docusign/pricing.md
- `Figma pricing page full-page screenshot, monthly billing` --semantically_similar_to--> `Adobe Acrobat Sign pricing analysis`  [AMBIGUOUS] [semantically similar]
  product-development/product/competitive-research/competitors/adobe-acrobat-sign/images/pricing-monthly.png → product-development/product/competitive-research/competitors/adobe-acrobat-sign/pricing.md
- `Stitch (BETA) welcome/projects UI screenshot` --semantically_similar_to--> `Conga pricing analysis`  [AMBIGUOUS] [semantically similar]
  product-development/product/competitive-research/competitors/conga/images/pricing-monthly.png → product-development/product/competitive-research/competitors/conga/pricing.md
- `Bug: Version restore drops saved clause/field blocks` --semantically_similar_to--> `Investigation: Version Restore Abandonment`  [AMBIGUOUS] [semantically similar]
  product-development/engineering/bug-investigations/prototyping/bug-03-18-2026-version-restore-data-loss/investigation-plan.md → product-development/analytics/investigations/prototyping/2026-03-12-version-restore-abandonment.md
- `Talk outline` --conceptually_related_to--> `README.md (AI-Native Product OS)`  [INFERRED]
  docs/presentations/talk-outline.md → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Community marketplace plan, RFC, rollout and data model** — product_development_engineering_plans_starter_templates_community_marketplace, product_development_engineering_rfcs_starter_templates_community_marketplace_rfc, product_development_engineering_rfcs_starter_templates_community_marketplace_rfc_rollout_plan, product_development_engineering_rfcs_starter_templates_community_marketplace_rfc_published_templates, product_development_engineering_rfcs_starter_templates_community_marketplace_rfc_template_ratings [EXTRACTED 0.85]
- **Enterprise security and compliance blockers across accounts** — product_development_product_customers_accounts_crestview_financial_calls_summaries_2026_03_14_sso_saml, product_development_product_customers_accounts_crestview_financial_calls_summaries_2026_03_14_audit_log_gap, product_development_product_customers_accounts_meridian_health_calls_summaries_2026_03_19_hipaa_audit_trail, product_development_product_customers_accounts_meridian_health_calls_summaries_2026_03_19_baa, product_development_product_customers_accounts_acme_corp_calls_summaries_2026_03_10_sso_requirement [EXTRACTED 0.85]
- **Global search plan, RFC, and search tables** — product_development_engineering_plans_home_page_project_search, product_development_engineering_rfcs_home_page_project_search_rfc, product_development_engineering_rfcs_home_page_project_search_rfc_search_index, product_development_engineering_rfcs_home_page_project_search_rfc_search_events [EXTRACTED 0.85]
- **Repo-wide architecture decisions** — adr_0001, adr_0002, adr_0003, adr_0004, adr_0006, adr_0007, adr_0008 [EXTRACTED 0.90]
- **Bi-Weekly Update Workflow Steps 1-5** — product_development_product_workflows_bi_weekly_update_step_1_eng_status, product_development_product_workflows_bi_weekly_update_step_2_call_synthesis, product_development_product_workflows_bi_weekly_update_step_3_customer_updates, product_development_product_workflows_bi_weekly_update_step_4_push_to_gdoc, product_development_product_workflows_bi_weekly_update_step_5_review [EXTRACTED 0.90]
- **Competitive Strategy Plan Agents and Assembly** — product_development_product_strategy_plans_example_product_competitive_strategy_plan_agent1, product_development_product_strategy_plans_example_product_competitive_strategy_plan_agent2, product_development_product_strategy_plans_example_product_competitive_strategy_plan_agent3, product_development_product_strategy_plans_example_product_competitive_strategy_plan_agent4, product_development_product_strategy_plans_example_product_competitive_strategy_plan_assembly [EXTRACTED 0.90]
- **Dropbox Sign pricing tier ladder** — product_development_product_competitive_research_competitors_dropbox_sign_pricing_free_tier, product_development_product_competitive_research_competitors_dropbox_sign_pricing_essentials_tier, product_development_product_competitive_research_competitors_dropbox_sign_pricing_standard_tier, product_development_product_competitive_research_competitors_dropbox_sign_pricing_enterprise_tier [EXTRACTED 0.90]
- **Screenshots cited by PandaDoc pricing doc (all showing Lovable pricing, not PandaDoc)** — product_development_product_competitive_research_competitors_pandadoc_images_pricing_monthly, product_development_product_competitive_research_competitors_pandadoc_images_pricing_monthly_cropped, product_development_product_competitive_research_competitors_pandadoc_images_pricing_yearly, product_development_product_competitive_research_competitors_pandadoc_images_pricing_yearly_cropped, product_development_product_competitive_research_competitors_pandadoc_images_tier_free, product_development_product_competitive_research_competitors_pandadoc_images_tier_mid, product_development_product_competitive_research_competitors_pandadoc_images_tier_teams, product_development_product_competitive_research_competitors_pandadoc_images_tier_enterprise [EXTRACTED 0.90]
- **Role-specific onboarding guides** — team_onboarding_guides_onboarding_product, team_onboarding_guides_onboarding_engineering, team_onboarding_guides_onboarding_design, team_onboarding_guides_onboarding_analytics, team_onboarding_guides_onboarding_data_engineering [EXTRACTED 0.90]
- **Version history plan, RFC and workflow_versions table** — product_development_engineering_plans_prototyping_version_history, product_development_engineering_rfcs_prototyping_version_history_rfc, product_development_engineering_rfcs_prototyping_version_history_rfc_workflow_versions, product_development_engineering_plans_prototyping_version_history_workflow_versions [EXTRACTED 0.90]
- **Volta Energy account documentation set** — product_development_product_customers_accounts_volta_energy_claude, product_development_product_customers_accounts_volta_energy_account_context, product_development_product_customers_accounts_volta_energy_calls_summaries_2026_03_13, product_development_product_customers_accounts_volta_energy_calls_summaries_2026_03_24, product_development_product_customers_accounts_volta_energy_calls_transcripts_2026_03_13, product_development_product_customers_accounts_volta_energy_calls_transcripts_2026_03_24 [EXTRACTED 0.90]
- **Data engineering RFC and plan pairs for billing, domains, search, versions, marketplace** — product_development_data_engineering_rfcs_billing_credit_ledger_model_rfc, product_development_data_engineering_rfcs_deployment_domain_events_pipeline_rfc, product_development_data_engineering_rfcs_home_page_search_events_pipeline_rfc, product_development_data_engineering_rfcs_prototyping_version_snapshots_pipeline_rfc, product_development_data_engineering_rfcs_starter_templates_marketplace_analytics_rfc [EXTRACTED 0.90]
- **Customer Onboarding Four Phases** — product_development_product_sales_enablement_customer_onboarding_guide_phase1_setup, product_development_product_sales_enablement_customer_onboarding_guide_phase2_configuration, product_development_product_sales_enablement_customer_onboarding_guide_phase3_training, product_development_product_sales_enablement_customer_onboarding_guide_phase4_golive [EXTRACTED 0.95]
- **Dropbox Sign teardown document set** — product_development_product_competitive_research_competitors_dropbox_sign_claude, product_development_product_competitive_research_competitors_dropbox_sign_pricing, product_development_product_competitive_research_competitors_dropbox_sign_tldr [EXTRACTED 0.95]
- **February 2026 quarterly objectives** — product_development_product_workflows_bi_weekly_update_reference_2026_02_11_okr1_extraction_quality, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_okr2_enterprise_publishing, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_okr3_platform_integrations [EXTRACTED 0.95]
- **Ironclad teardown document set** — product_development_product_competitive_research_competitors_ironclad_claude, product_development_product_competitive_research_competitors_ironclad_pricing, product_development_product_competitive_research_competitors_ironclad_tldr [EXTRACTED 0.95]
- **March 2026 sprint feature scope (version history, credit dashboard, custom domains)** — product_development_product_meetings_sprint_planning_docs_2026_03_10_sprint_planning_version_history, product_development_product_meetings_sprint_planning_docs_2026_03_10_sprint_planning_credit_usage_dashboard, product_development_product_meetings_sprint_planning_docs_2026_03_10_sprint_planning_custom_domains [EXTRACTED 0.95]
- **Meeting types tracked in the meetings folder** — product_development_product_meetings_claude_team_bi_weekly, product_development_product_meetings_claude_standup, product_development_product_meetings_claude_sprint_planning [EXTRACTED 0.95]
- **New Feature Intake six-step flow** — product_development_product_workflows_new_feature_intake_workflow_spec_step_capture_problem, product_development_product_workflows_new_feature_intake_workflow_spec_step_identify_evidence, product_development_product_workflows_new_feature_intake_workflow_spec_step_check_existing_entry, product_development_product_workflows_new_feature_intake_workflow_spec_step_draft_intent, product_development_product_workflows_new_feature_intake_workflow_spec_step_resolve_constraints, product_development_product_workflows_new_feature_intake_workflow_spec_step_create_prd [EXTRACTED 0.95]
- **example_product core platform systems** — product_development_product_product_context_example_product_platform_overview_extraction_engine, product_development_product_product_context_example_product_platform_overview_publishing_pipeline, product_development_product_product_context_example_product_platform_overview_collaboration_layer, product_development_product_product_context_example_product_platform_overview_admin_console [EXTRACTED 0.95]
- **Seven stages of the product loop** — reference_product_loop_stage_signals, reference_product_loop_stage_hypotheses, reference_product_loop_stage_validation, reference_product_loop_stage_prototyping, reference_product_loop_stage_prds, reference_product_loop_stage_engineering, reference_product_loop_stage_rollout [EXTRACTED 0.95]
- **Canonical reference documents** — reference_metrics, reference_segments, reference_terminology, reference_status_definitions, reference_sla_policy, reference_decision_types [INFERRED 0.75]
- **Enterprise compliance and collaboration blockers across pilot customers** — product_development_product_workflows_bi_weekly_update_reference_2026_02_11_sso_saml, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_audit_logging, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_team_workspaces, meridian_health_account, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_cloudkitchen, product_development_product_workflows_bi_weekly_update_reference_2026_02_11_nexus_financial [INFERRED 0.80]
- **Completed A/B experiments feeding analytics sweep** — exp_low_balance_warning, exp_one_click_deploy_cta, exp_prompt_suggestions [INFERRED 0.80]
- **Version history, rollback and diff demand** — product_development_product_customers_accounts_acme_corp_calls_summaries_2026_03_18_rollback_incident, product_development_product_customers_accounts_acme_corp_calls_summaries_2026_03_18_version_diff_request, product_development_product_customers_accounts_novabridge_calls_summaries_2026_03_14_version_history [INFERRED 0.80]
- **Credit usage analytics, ledger pipeline and dashboard stack** — product_development_analytics_metrics_billing_credit_usage_metrics, product_development_analytics_schemas_billing_credit_transactions, product_development_data_engineering_rfcs_billing_credit_ledger_model_rfc, product_development_data_engineering_plans_billing_credit_ledger_model, product_development_engineering_plans_billing_credit_usage_dashboard, product_development_analytics_investigations_billing_2026_03_10_credit_depletion_churn_analysis [INFERRED 0.85]
- **Custom domains metrics, funnel investigation and events pipeline** — product_development_analytics_metrics_deployment_custom_domains_metrics, product_development_analytics_investigations_deployment_2026_03_18_custom_domain_adoption_funnel, product_development_analytics_playbooks_funnel_analysis, product_development_data_engineering_rfcs_deployment_domain_events_pipeline_rfc, product_development_data_engineering_plans_deployment_domain_events_pipeline, product_development_analytics_schemas_deployment_domain_certificates [INFERRED 0.85]
- **Signal ingestion via signals.py into signals.csv** — signals_csv, handoff_publish_stage, analytics_to_signals, product_intelligence_agent [INFERRED 0.85]

## Communities (76 total, 23 thin omitted)

### Community 0 - "Product OS Architecture ADRs"
Cohesion: 0.07
Nodes (45): ADR 0001: Structured navigation over embeddings, ADR 0002: feature-index.yaml as join table, ADR 0003: Human approval for canonical writes, ADR 0004: One agent per session, ADR 0005: Opportunity and hypothesis layer (superseded), ADR 0006: Two-track PRD review, ADR 0007: TeamOSTemplate is the integration layer, ADR 0008: Hypothesis is the one discovery artifact (+37 more)

### Community 1 - "Version History Planning"
Cohesion: 0.06
Nodes (39): Version history plan, version-history-metrics, version-snapshots-pipeline plan, version-history-prd, project_versions analytics schema, Non-destructive restore flow, workflow_versions table (plan), Version History RFC (+31 more)

### Community 2 - "Feature Artifact Folders A"
Cohesion: 0.06
Nodes (34): eng-rfc, figma, prd, queries, table-schemas, eng-plan, figma, prd (+26 more)

### Community 3 - "Lovable and PandaDoc Pricing"
Cohesion: 0.09
Nodes (33): Lovable pricing page, PandaDoc competitor folder index, Screenshot: full Lovable pricing page, monthly view, with FAQ and footer, Screenshot: Lovable pricing tiers (Free $0, Pro $25, Business $50, Enterprise custom), cropped, Screenshot: full Lovable pricing page, 'yearly' view (Annual toggle appears off), Screenshot: Lovable pricing tiers, 'yearly' crop (Annual toggle appears off), Screenshot: Lovable Enterprise tier column (Custom, SCIM, audit logs), Screenshot: Lovable Free tier column ($0, 5 daily credits) (+25 more)

### Community 4 - "Custom Domains Analytics"
Cohesion: 0.10
Nodes (29): Investigation: Custom Domain Adoption Funnel Drop-off, Finding: DNS configuration step is largest drop-off, Custom Domains Metrics, Funnel Analysis Playbook, Schema: domain_certificates, dim_custom_domains (SCD Type 2), fact_domain_events, Domain Events Pipeline - Implementation Plan (+21 more)

### Community 5 - "Community Marketplace Analytics"
Cohesion: 0.09
Nodes (28): Experiment: Personalized Template Recommendations vs Category Browse, Recommended for You algorithm (weights 0.4/0.3/0.2/0.1), Investigation: Template Fork-to-Publish Conversion, Document Template Marketplace Metrics, Schema: published_templates, Schema: template_forks, dim_published_templates, fact_template_forks (+20 more)

### Community 6 - "Feature Artifact Folders B"
Cohesion: 0.07
Nodes (29): billing, credit-usage-dashboard, referral-tracking, sso-integration, team-seat-management, bug-investigations, dashboards, data-eng-plan (+21 more)

### Community 7 - "Credit Usage Analytics"
Cohesion: 0.10
Nodes (26): Execution Path (agent-direct vs engineering-mediated), Review Tier, Low-balance warning experiment results, Investigation: Credit Depletion and Churn, Credit Usage Dashboard PRD, Finding: depleted users churn 3.2x more within 14 days, Credit Usage Metrics, Schema: credit_transactions (+18 more)

### Community 8 - "Global Search Analytics"
Cohesion: 0.09
Nodes (26): Investigation: High Zero-Results Rate in Search, Recommendation R1: pg_trgm fuzzy matching fallback, Global Search (Cmd+K) Metrics, Schema: search_events, dim_search_results, fact_search_events, Search Events Data Pipeline - Plan, Project Search RFC (engineering) (+18 more)

### Community 9 - "Business Info and Personas"
Cohesion: 0.10
Nodes (26): example_product Labs Business Info, Key Metrics (March 2026), Pricing tiers (Free, Pro, Teams, Enterprise), Target Market, Jobs to Be Done & User Personas, JTBD 2: Stand up a client-facing intake process fast, JTBD 1: Get out of manual data entry, JTBD 3: Prove a new workflow before rolling it out (+18 more)

### Community 10 - "Feature Artifact Folders C"
Cohesion: 0.08
Nodes (25): bug-investigations, dashboards, data-eng-plan, data-eng-rfc, eng-plan, eng-rfc, experiments, figma (+17 more)

### Community 11 - "Customer Account Contexts"
Cohesion: 0.08
Nodes (25): Acme Corp account context, One-Click Publish (Acme P0 request / beta), Acme check-in summary 2026-03-18, Acme March 13 rollback incident (silently dropped 3 approval steps), Visual version diff request, Acme check-in transcript 2026-03-18, Acme Corp account index, Axiom Logistics account context (+17 more)

### Community 12 - "Feature Artifact Folders D"
Cohesion: 0.08
Nodes (24): eng-plan, figma, tickets, home-page, activity-feed, project-search, prompt-suggestions, bug-investigations (+16 more)

### Community 13 - "Axiom and Crestview Follow-ups"
Cohesion: 0.09
Nodes (24): Axiom QBR summary 2026-03-12, CargoWise customs/TMS integration request, API rate limiting at scale (500 calls/min vs 200 limit), Axiom follow-up summary 2026-03-24, Volta Energy account, Environment variable management UI with secure secrets, API usage monitoring dashboard (shipped Mar 20), Preview environments for staging (+16 more)

### Community 14 - "AI Extraction Quality"
Cohesion: 0.10
Nodes (21): Extraction Success Rate (ESR), AI Extraction v3 RFC, ai-gen-v3-prd, project-generations table, v3 staged cohort rollout (5%->25%->100%), Billing CONTEXT, Credit usage dashboard PRD, SSO PRD (+13 more)

### Community 15 - "Dropbox Sign and v0 Pricing"
Cohesion: 0.14
Nodes (21): Dropbox Sign Competitive Teardown (index), Dropbox Sign (lightweight e-signature, sign.dropbox.com), Screenshot: v0 Plans and Pricing page with tiers, model pricing and FAQ (monthly), Screenshot (cropped): v0 pricing tiers Free $0, Team $30, Business $100, Enterprise custom, Screenshot: v0 Plans and Pricing page with model pricing and FAQ (yearly capture), Screenshot (cropped): v0 pricing tiers Free/Team/Business/Enterprise (yearly capture), Screenshot: v0 Enterprise tier header (Custom Pricing), Screenshot: v0 Free tier header ($0/month) (+13 more)

### Community 16 - "Feature Artifact Folders E"
Cohesion: 0.11
Nodes (19): bug-investigations, dashboards, data-eng-plan, data-eng-rfc, eng-plan, eng-rfc, experiments, figma (+11 more)

### Community 17 - "Feature Intake Workflow"
Cohesion: 0.17
Nodes (17): .claude/commands/customer-call.md, /prd command, hypothesis, read_first, extraction-quality, extraction-confidence-scoring, New Feature Intake Workflow (CLAUDE.md), New Feature Intake Workflow Spec (+9 more)

### Community 18 - "Pilot Customers and OKRs"
Cohesion: 0.16
Nodes (18): Meridian Health, example_product Bi-Weekly Update (2026-02-11), Aether Logistics, Audit Logging, Clause & Field Block Library, CloudKitchen, Document Storage Export, Dropbox Sign (competitor) (+10 more)

### Community 19 - "Ironclad and Replit Pricing"
Cohesion: 0.14
Nodes (17): Ironclad Competitive Teardown (index), Ironclad (contract lifecycle management platform, ironcladapp.com), Screenshot: Replit pricing page, monthly billing, with FAQ and footer, Screenshot (cropped): Replit pricing, monthly (Starter Free, Core $20, Pro $100, Enterprise custom), Screenshot: Replit Enterprise tier card (custom, SSO/SAML, VPC peering), Screenshot: Replit Starter (Free) tier card, Ironclad Pricing Analysis, Ironclad vs example_product pricing comparison (+9 more)

### Community 20 - "Version History Metrics"
Cohesion: 0.18
Nodes (15): Experiment: Version History Onboarding Tooltip, Version history onboarding tooltip (flag version_history_onboarding_tooltip), Investigation: Version Restore Abandonment, One-Click Publish Metrics, Automation Run Error Codes, Version History Metrics, Legacy vs current table naming (project/workflow, generation/automation run, deploy/publish), Schema: workflow_automation_runs (project_generations) (+7 more)

### Community 21 - "Reference Definitions"
Cohesion: 0.14
Nodes (14): ADR 0003: Human approval for canonical writes, ADR 0006: Two-track PRD review, Reference (CLAUDE.md), ai-native-product-os.md, discovery-artifact-types.md, metrics.md, product-loop.md, segments.md (+6 more)

### Community 22 - "Sprint Planning Decisions"
Cohesion: 0.23
Nodes (14): Sprint Planning Doc — March 10, 2026, Platform billing usage endpoint dependency, Credit Usage Dashboard (EXAMPLE_PRODUCT-1085/1086/1093/1098), Custom Domains (EXAMPLE_PRODUCT-1090), INFRA-412 Wildcard TLS cert provisioning, Version History MVP (EXAMPLE_PRODUCT-1071/1072/1095), Sprint Planning Summary — March 10, 2026, Decision: Credit dashboard uses hourly batch updates, not real-time (+6 more)

### Community 23 - "Metric Watch Config"
Cohesion: 0.15
Nodes (12): metrics, cadence, id, name, rules, snapshot, target, target_source (+4 more)

### Community 24 - "Collaboration and Workspaces"
Cohesion: 0.18
Nodes (11): Acme Corp call summaries, Team Workspaces GA launch (Feb 28), Clause & Field Block Library PRD, Component library engineering plan, reference/metrics.md (Time-to-Publish target), Clause & Field Block Library feature, Team Workspaces PRD, Workspaces RFC (+3 more)

### Community 25 - "Bi-Weekly Review March 4"
Cohesion: 0.24
Nodes (11): Bi-Weekly Product Review — March 4, 2026, One-Click Publish RFC, Meridian Health account context, Enterprise pipeline (Meridian Health, NovaTech), Extraction latency regression (extract-3.2, P95 7.5s to 11s), One-Click Publish beta readiness (March 24 target), Bi-Weekly Review Summaries (rolling), Decision: Inference optimization sprint with model-selector fallback (+3 more)

### Community 26 - "Customer Onboarding Process"
Cohesion: 0.24
Nodes (11): Processes Index, Customer Onboarding Checklist, Onboarding stages: pre-onboarding, kickoff, setup, enablement, health check, ongoing, example_product Customer Onboarding Guide, 90-Day Success Plan Template, architecture.yaml customer configuration, Onboarding Escalation Process, Phase 1: Setup (Days 1-2) (+3 more)

### Community 27 - "Meetings and SSO"
Cohesion: 0.20
Nodes (10): Meetings Index, Meeting Docs Naming Convention (YYYY-MM-DD-name-topic), Sprint Planning Meeting (biweekly), Standup Meeting (daily), Team Bi-Weekly Meeting (biweekly), Daily Standup Template — March 21, 2026, Bi-Weekly Review — February 18, 2026, Analytics CLAUDE.md (+2 more)

### Community 28 - "Bi-Weekly Update Workflow"
Cohesion: 0.29
Nodes (10): Bi-Weekly Update Workflow, Step 1: Engineering Status, Three OKR objectives (Extraction Quality, Enterprise & Publishing, Platform & Integrations), Step 2: Customer Call Synthesis, Step 3: Customer Updates, Active pilot customers (Meridian Health, CloudKitchen, Nexus Financial, Aether Logistics), Step 4: Push to Google Doc, Step 5: Review & Finalization (+2 more)

### Community 29 - "Volta Energy Account"
Cohesion: 0.22
Nodes (9): Axiom, Improved inline field mapping for nested forms, Site/environment variable management, Volta Energy Account Context, Volta Call Summary 2026-03-13, Volta Call Transcript 2026-03-13, Volta Energy Account Index, Volta Energy (+1 more)

### Community 30 - "Credit Transactions Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 31 - "Domain Certificates Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 32 - "Project Generations Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 33 - "Project Versions Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 34 - "Published Templates Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 35 - "Search Events Schema"
Cohesion: 0.22
Nodes (9): database, description, owner, refresh, schema, schema_doc, upstream, used_by (+1 more)

### Community 36 - "Template Forks Schema"
Cohesion: 0.22
Nodes (9): template_forks, database, description, owner, refresh, schema, schema_doc, upstream (+1 more)

### Community 37 - "Platform and Publishing Context"
Cohesion: 0.22
Nodes (9): Launch Emails Index, one-click-deploy-launch.md, One-Click Publish (Q1 flagship feature), Product Context Index, example_product Labs integration points (Developer Console, CLI, Cloud), example_product Platform Overview, Admin Console (users, billing, SSO, audit logs, usage analytics), Publishing Pipeline (One-Click Publish, custom domains, previews) (+1 more)

### Community 38 - "Deployments Schema"
Cohesion: 0.25
Nodes (8): database, description, owner, refresh, schema, upstream, used_by, deployments

### Community 39 - "Organizations Schema"
Cohesion: 0.25
Nodes (8): database, description, owner, refresh, schema, upstream, used_by, organizations

### Community 40 - "Projects Schema"
Cohesion: 0.25
Nodes (8): database, description, owner, refresh, schema, upstream, used_by, projects

### Community 41 - "Subscriptions Schema"
Cohesion: 0.25
Nodes (8): database, description, owner, refresh, schema, upstream, used_by, subscriptions

### Community 42 - "Users Schema"
Cohesion: 0.25
Nodes (8): users, database, description, owner, refresh, schema, upstream, used_by

### Community 43 - "Team Onboarding Guides"
Cohesion: 0.52
Nodes (7): Team (CLAUDE.md), Onboarding: Analytics, Onboarding: Data Engineering, Onboarding: Design, Onboarding: Engineering, Onboarding: General, Onboarding: Product

### Community 44 - "Credit Usage Dashboard Plan"
Cohesion: 0.47
Nodes (6): Credit Usage Dashboard RFC, credit_transactions table, credit-usage-dashboard plan, credit-usage-dashboard-prd, GET /api/billing/usage endpoints, UsageDashboard page and billing components

### Community 45 - "Community Marketplace Feature"
Cohesion: 0.33
Nodes (6): Community Marketplace PRD, Community Marketplace plan, Community Marketplace RFC, Template network effects flywheel, Community Marketplace feature (user-published templates), Template admin review queue (24h SLA)

### Community 46 - "Bolt.new Pricing Screenshots"
Cohesion: 0.40
Nodes (5): Screenshot: Bolt.new pricing page, yearly billing (Free $0, Pro $18, Teams $27, Enterprise custom) with FAQ, Screenshot: Bolt.new Enterprise tier card (custom, SSO, audit logs, 24/7 support), Screenshot: Bolt.new Free tier card ($0, 300K daily / 1M monthly tokens), Screenshot: Bolt.new Pro tier card ($25/mo monthly, 10M tokens), Screenshot: Bolt.new Teams tier card ($30/member/mo monthly, Popular)

### Community 47 - "Progressive Disclosure Design"
Cohesion: 0.50
Nodes (4): Feature-centered reassembly, Progressive disclosure, Signals Index, AI-Native Product OS

### Community 48 - "Stackline Account"
Cohesion: 0.50
Nodes (4): Stackline Call Summary 2026-03-12, Stackline, API access / embed vendor-onboarding workflows request, API-first competitor churn risk

### Community 49 - "Volta Call March 24"
Cohesion: 0.67
Nodes (3): Data export to CSV/PDF, Volta Call Summary 2026-03-24, Volta Call Transcript 2026-03-24

### Community 50 - "One-Click Publish Launch"
Cohesion: 1.00
Nodes (3): One-Click Publish, One-Click Publish Launch Email, One-Click Publish PRD

### Community 51 - "Team Workspaces RFC"
Cohesion: 0.67
Nodes (3): Team Workspaces RFC, team-workspaces-prd, workspace entity + workspace_membership roles

### Community 52 - "Sales Enablement Index"
Cohesion: 0.67
Nodes (3): Sales Enablement Index, Competitive research index, customer-onboarding-guide.md

## Ambiguous Edges - Review These
- `Investigation: Version Restore Abandonment` → `Bug: Version restore drops saved clause/field blocks`  [AMBIGUOUS]
  product-development/engineering/bug-investigations/prototyping/bug-03-18-2026-version-restore-data-loss/investigation-plan.md · relation: semantically_similar_to
- `Experiment: Personalized suggestions` → `Search Dashboards`  [AMBIGUOUS]
  product-development/analytics/experiments/home-page/prompt-suggestions-03-10-2026-experiment-results.md · relation: conceptually_related_to
- `Bug: Suggestions endpoint 500 for users with >50 workflows` → `Bug: Workflow card thumbnails stale`  [AMBIGUOUS]
  product-development/engineering/bug-investigations/home-page/bug-03-15-2026-suggestions-not-loading/investigation-plan.md · relation: semantically_similar_to
- `Custom Domains RFC` → `One-Click Publish RFC (stub)`  [AMBIGUOUS]
  product-development/engineering/rfcs/deployment/one-click-deploy-rfc.md · relation: conceptually_related_to
- `Adobe Acrobat Sign pricing analysis` → `Figma pricing page full-page screenshot, monthly billing`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/adobe-acrobat-sign/images/pricing-monthly.png · relation: semantically_similar_to
- `Conga pricing analysis` → `Stitch (BETA) welcome/projects UI screenshot`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/conga/images/pricing-monthly.png · relation: semantically_similar_to
- `DocuSign pricing analysis` → `Bolt pricing page full-page screenshot, monthly billing, with FAQ`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/docusign/images/pricing-monthly.png · relation: semantically_similar_to
- `Dropbox Sign Enterprise tier (custom pricing)` → `Screenshot: v0 Enterprise tier header (Custom Pricing)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/dropbox-sign/images/tier-enterprise.png · relation: conceptually_related_to
- `Dropbox Sign Essentials tier ($20/user/mo)` → `Screenshot: v0 Team tier header ($30/user/month, Popular)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/dropbox-sign/images/tier-mid.png · relation: conceptually_related_to
- `Dropbox Sign Free tier ($0, 3 requests/mo)` → `Screenshot: v0 Free tier header ($0/month)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/dropbox-sign/images/tier-free.png · relation: conceptually_related_to
- `Dropbox Sign Standard tier ($30/user/mo)` → `Screenshot: v0 Business tier header ($100/user/month)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/dropbox-sign/images/tier-teams.png · relation: conceptually_related_to
- `Ironclad Enterprise tier (custom)` → `Screenshot: Replit Enterprise tier card (custom, SSO/SAML, VPC peering)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/ironclad/images/tier-enterprise.png · relation: conceptually_related_to
- `Ironclad has no free tier (sales-led demo/sandbox)` → `Screenshot: Replit Starter (Free) tier card`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/ironclad/images/tier-free.png · relation: conceptually_related_to
- `Design index (CLAUDE.md)` → `Engineering index (CLAUDE.md)`  [AMBIGUOUS]
  product-development/design/CLAUDE.md · relation: conceptually_related_to
- `Lovable pricing page` → `PandaDoc Pricing Model and Tiers`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/pandadoc/pricing.md · relation: conceptually_related_to
- `PandaDoc tiers: Free, Pro $19, Business $49, Enterprise custom` → `Screenshot: Lovable Pro tier column ($25/mo, 100 credits)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/pandadoc/images/tier-mid.png · relation: conceptually_related_to
- `PandaDoc tiers: Free, Pro $19, Business $49, Enterprise custom` → `Screenshot: Lovable Business tier column ($50/mo, SSO, role-based access)`  [AMBIGUOUS]
  product-development/product/competitive-research/competitors/pandadoc/images/tier-teams.png · relation: conceptually_related_to

## Knowledge Gaps
- **213 isolated node(s):** `Bug: Password-protected preview links return 403`, `Experiment: Low-Balance Warning Banner`, `Experiment: Publish to your domain CTA`, `Experiment: Personalized suggestions`, `Stackline Call Summary 2026-03-12` (+208 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 430 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Extraction Quality CONTEXT` connect `AI Extraction Quality` to `Version History Planning`?**
  _High betweenness centrality (0.117) - this node is a cross-community bridge._
- **What connects `Bug: Password-protected preview links return 403`, `Experiment: Low-Balance Warning Banner`, `Experiment: Publish to your domain CTA` to the rest of the system?**
  _213 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Product OS Architecture ADRs` be split into smaller, more focused modules?**
  _Cohesion score 0.07184325108853411 - nodes in this community are weakly interconnected._
- **Why does `example_product Product Context` connect `Version History Planning` to `AI Extraction Quality`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Should `Version History Planning` be split into smaller, more focused modules?**
  _Cohesion score 0.06477732793522267 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Investigation: Version Restore Abandonment` and `Bug: Version restore drops saved clause/field blocks`?**
  _Edge tagged AMBIGUOUS (relation: semantically_similar_to) - confidence is low._
- **What is the exact relationship between `Experiment: Personalized suggestions` and `Search Dashboards`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._