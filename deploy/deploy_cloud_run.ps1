<#
COVACH Phase 8 Google Cloud & Firebase Deployment Runbook (asia-south1)
IMPORTANT: Review monthly cost estimate and set billing alerts BEFORE running!
Run step-by-step in PowerShell after running `gcloud auth login` and `firebase login`.
#>

param(
  [Parameter(Mandatory = $true)] [string]$ProjectId,
  [string]$Region = "asia-south1",
  [string]$SqlInstance = "covach-pg-prod",
  [string]$ServiceAccountName = "covach-api-sa"
)

$ErrorActionPreference = "Stop"
$SaEmail = "$ServiceAccountName@$ProjectId.iam.gserviceaccount.com"
$BucketName = "$ProjectId-covach-private-vault"

Write-Host "=== 1. Enable Required GCP APIs ==="
gcloud config set project $ProjectId
gcloud services enable `
  run.googleapis.com `
  sqladmin.googleapis.com `
  secretmanager.googleapis.com `
  storage.googleapis.com `
  cloudbuild.googleapis.com `
  artifactregistry.googleapis.com

Write-Host "=== 2. Create Least-Privilege Service Account ==="
gcloud iam service-accounts create $ServiceAccountName --display-name="COVACH API Least-Privilege SA"
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$SaEmail" --role="roles/cloudsql.client"
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$SaEmail" --role="roles/secretmanager.secretAccessor"
gcloud projects add-iam-policy-binding $ProjectId --member="serviceAccount:$SaEmail" --role="roles/storage.objectUser"

Write-Host "=== 3. Create Private Cloud Storage Bucket (no public access) ==="
gcloud storage buckets create "gs://$BucketName" `
  --location=$Region `
  --uniform-bucket-level-access `
  --public-access-prevention

Write-Host "=== 4. Create Cloud SQL PostgreSQL with Automated Daily Backups + PITR ==="
gcloud sql instances create $SqlInstance `
  --database-version=POSTGRES_16 `
  --tier=db-f1-micro `
  --region=$Region `
  --storage-type=SSD `
  --storage-size=10GB `
  --backup-start-time=20:00 `
  --enable-point-in-time-recovery

gcloud sql databases create covach --instance=$SqlInstance
Write-Host "Create DB user manually with a strong password:"
Write-Host "  gcloud sql users create covach_user --instance=$SqlInstance --password='<STRONG_DB_PASSWORD>'"

Write-Host "=== 5. Store Secrets in Google Secret Manager (prompted securely, never hardcoded) ==="
Write-Host "Example:"
Write-Host "  'YOUR_GEMINI_KEY' | gcloud secrets create GEMINI_API_KEY --data-file=-"
Write-Host "  'postgresql+psycopg2://covach_user:PWD@/covach?host=/cloudsql/$ProjectId`:$Region`:$SqlInstance' | gcloud secrets create DATABASE_URL --data-file=-"

Write-Host "=== 6. Deploy Staging Service First (HTTPS only, unauthenticated ingress allowed only so Firebase ID tokens gate endpoints) ==="
Write-Host "gcloud run deploy covach-api-staging ``"
Write-Host "  --source .\backend ``"
Write-Host "  --region $Region ``"
Write-Host "  --service-account $SaEmail ``"
Write-Host "  --add-cloudsql-instances $ProjectId`:$Region`:$SqlInstance ``"
Write-Host "  --set-env-vars APP_ENV=staging,GCP_PROJECT_ID=$ProjectId,GCS_BUCKET_NAME=$BucketName,USE_SECRET_MANAGER=true,FIREBASE_PROJECT_ID=$ProjectId,CORS_ORIGINS=https://covach-ai-app.web.app ``"
Write-Host "  --allow-unauthenticated ``"
Write-Host "  --min-instances 0 --max-instances 3"

Write-Host "=== 7. Backup Restore Drill & Rollback Commands ==="
Write-Host "List backups:   gcloud sql backups list --instance=$SqlInstance"
Write-Host "Test restore:   gcloud sql backups restore <BACKUP_ID> --restore-instance=$SqlInstance-restore-test --backup-instance=$SqlInstance"
Write-Host "Rollback Run:   gcloud run services update-traffic covach-api-prod --region=$Region --to-revisions=<PREVIOUS_REVISION>=100"
