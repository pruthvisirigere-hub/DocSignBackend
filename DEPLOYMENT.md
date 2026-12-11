# Backend deployment — one-time setup

This repo (`backend/`) deploys independently from the frontend — separate GitHub repo,
separate AWS resources (see `frontend/DEPLOYMENT.md`). The two only need to agree on this
backend's public URL (for the frontend's `NEXT_PUBLIC_API_URL`) and the frontend's URL (for
this backend's `CORS_ALLOWED_ORIGINS`, set via Terraform below).

After this setup, every push to `main` deploys itself: app code changes zip + upload a new
Elastic Beanstalk application version; changes under `infra/**` run `terraform apply`
unattended. Nothing else needs a human click.

Do these once, in order, with your own AWS credentials (`aws configure`):

## 1. Create the GitHub repo and push

```
gh repo create <owner>/<repo> --private --source=. --push
# or create it on github.com and:
git remote add origin git@github.com:<owner>/<repo>.git
git push -u origin main
```

## 2. Bootstrap Terraform remote state (local state, run once)

```
cd infra/bootstrap
terraform init
terraform apply -var="state_bucket_name=<globally-unique-bucket-name>"
```
Note the `state_bucket` and `lock_table` outputs. (If you already bootstrapped state for the
frontend stack, you can reuse that bucket/table here instead — just use a different `key` in
`infra/providers.tf`, which it already has.)

## 3. Point `infra/` at that backend

Edit `infra/providers.tf`: replace `REPLACE_WITH_STATE_BUCKET_NAME` (both places) with the
bucket name from step 2.

Copy `infra/terraform.tfvars.example` to `infra/terraform.tfvars` and fill in
`github_repository` and `frontend_url`. If the frontend isn't deployed yet, use a placeholder
and update it later (just re-run `terraform apply` — `CORS_ALLOWED_ORIGINS` is an EB runtime
env var, not baked into an image, so no rebuild is needed).

## 4. Apply — creates the RDS database, EB application/environment, and IAM roles

```
cd infra
terraform init
terraform apply
```
This takes several minutes (RDS provisioning is the slow part). Note the `environment_url`,
`app_deploy_role_arn`, and `infra_deploy_role_arn` outputs.

The environment comes up running EB's default sample app — the real app ships on the first
push in step 7.

## 5. Set GitHub repo secrets and variables (Settings → Secrets and variables → Actions)

| Type | Name | Value |
|---|---|---|
| Secret | `AWS_ROLE_ARN` | `app_deploy_role_arn` output |
| Variable | `AWS_REGION` | e.g. `us-east-1` |
| Variable | `EB_APPLICATION_NAME` | `eb_application_name` output |
| Variable | `EB_ENVIRONMENT_NAME` | `eb_environment_name` output |
| Variable | `INFRA_DEPLOY_ROLE_ARN` | `infra_deploy_role_arn` output |

No AWS access keys as secrets anywhere — auth is via OIDC role assumption.

## 6. Protect `main`

Settings → Branches → require the `test` status check before merge. This is the only
human-in-the-loop step in the whole pipeline — review happens at PR time, not deploy time.

## 7. Verify

Push a trivial change to `main` and confirm the `Test and Deploy` workflow runs and
`environment_url` serves the real app (not the EB sample app) within a few minutes.

---

**Give the frontend team `environment_url`** so they can set it as `NEXT_PUBLIC_API_URL` in
the frontend repo's variables.
