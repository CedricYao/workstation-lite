#!/bin/bash
set -e

# Default configuration
SERVICE_NAME=${SERVICE_NAME:-"workstation-lite"}
REGION=${REGION:-"us-central1"}

# Get project ID from environment or gcloud config
if [ -z "$PROJECT_ID" ]; then
    PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
fi

# Help message
if [[ "$1" == "--help" || "$1" == "-h" ]]; then
    echo "Usage: ./deploy.sh [SERVICE_NAME] [REGION]"
    echo "Environment variables PROJECT_ID, SERVICE_NAME, and REGION can also be used."
    exit 0
fi

# Argument support (backwards compatible with env vars)
SERVICE_NAME=${1:-$SERVICE_NAME}
REGION=${2:-$REGION}

if [ -z "$PROJECT_ID" ]; then
    echo "Error: No GCP project configured. Run 'gcloud config set project <YOUR_PROJECT_ID>' or set PROJECT_ID environment variable."
    exit 1
fi

# Fetch Project Number for IAM bindings
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
CB_SA="${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com"
CB_AGENT_SA="service-${PROJECT_NUMBER}@gcp-sa-cloudbuild.iam.gserviceaccount.com"
RUN_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

echo "Ensuring required IAM permissions for project $PROJECT_ID ($PROJECT_NUMBER)..."

# 1. Cloud Build & Agent permissions for Artifact Registry
echo "  - Granting Artifact Registry Admin to Cloud Build service accounts..."
for SA in "serviceAccount:$CB_SA" "serviceAccount:$CB_AGENT_SA"; do
    gcloud projects add-iam-policy-binding "$PROJECT_ID" \
        --member="$SA" \
        --role="roles/artifactregistry.admin" \
        --condition=None --quiet >/dev/null
done

# 2. Cloud Run service account permissions to manage GKE, Cloud Build, and Artifact Registry
echo "  - Granting required roles to Cloud Run service account ($RUN_SA)..."
for ROLE in "roles/container.admin" "roles/cloudbuild.builds.editor" "roles/artifactregistry.admin" "roles/iam.serviceAccountUser" "roles/viewer"; do
    gcloud projects add-iam-policy-binding "$PROJECT_ID" \
        --member="serviceAccount:$RUN_SA" \
        --role="$ROLE" \
        --condition=None --quiet >/dev/null
done

echo "Deploying $SERVICE_NAME to Google Cloud Run in $REGION for project $PROJECT_ID..."

# Deploy directly from source using Cloud Build integration
gcloud run deploy "$SERVICE_NAME" \
    --source . \
    --region "$REGION" \
    --project "$PROJECT_ID" \
    --no-allow-unauthenticated \
    --port 8080

echo "✅ Deployment complete!"
