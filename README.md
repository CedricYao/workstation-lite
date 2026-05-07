# Workstation Lite

Workstation Lite is a cloud workstation orchestration platform designed to manage developer environments on Google Cloud Platform (GCP). It provides a lightweight, cost-effective, and highly customizable alternative to managed Cloud Workstations by leveraging Google Cloud Run for the control plane and GKE Autopilot for the actual development environments.

## Architecture

Workstation Lite follows a monolith-like deployment model for simplicity and ease of deployment:

### 1. Control Plane (Cloud Run)
- **Backend**: A FastAPI application written in Python. It handles the orchestration logic, interacting with GCP services (GKE, Cloud Build, Artifact Registry) via the official Google Cloud SDKs and the Kubernetes Python client.
- **Frontend**: A React application built with TypeScript and Material UI (MUI). It provides the user interface for managing templates, workstations, and services.
- **Monolith Serving**: The FastAPI backend serves the React SPA from its `static` directory. This allows for a single container deployment to Cloud Run.

### 2. Workload Layer (GKE Autopilot)
- **Workstations**: Developer environments run as Pods in a GKE Autopilot cluster. Each workstation is backed by a Kubernetes `StatefulSet` and a `PersistentVolumeClaim` (PVC) to ensure data persistence across restarts.
- **Services**: Non-workstation pods (like databases or caches) can be run alongside workstations in the same namespace, accessible via Kubernetes DNS.

### 3. Image Management
- **Templates**: Workstation templates are defined by Dockerfiles stored in a ConfigMap.
- **Builds**: The app triggers **Cloud Build** to build custom Docker images from these templates and stores them in **Artifact Registry**.

---

## Core Concepts

- **Infrastructure**: The foundational GKE Autopilot cluster and network setup.
- **Images (Templates)**: Blueprints for workstations, stored as Dockerfiles and built into container images.
- **Workstations (Instances)**: Living development environments (Compute + Storage).
- **Services**: Supporting applications running in the cluster.

---

## Tech Stack

### Backend
- Python 3.11+
- FastAPI
- Pydantic
- Uvicorn
- Google Cloud Client Libraries (`google-cloud-container`, `google-cloud-build`, etc.)
- Kubernetes Python Client

### Frontend
- React 19
- TypeScript
- Material UI (MUI)
- Vite (Build tool)
- Monaco Editor (for Dockerfile editing)

---

## Project Structure

- `backend/app/main.py`: FastAPI app entry point, mounts routers and SPA middleware.
- `backend/app/api/`: REST API endpoints (`health.py`, `admin.py`, `workstations.py`, `services.py`).
- `backend/app/services/`: Integration logic for GCP services.
- `backend/app/models/`: Pydantic models for request/call validation.
- `frontend/src/`: React application source code.
- `plans/`: Project roadmaps and plans.

---

## Local Development

### Prerequisites
- Python 3.11+
- Node.js 20+
- Google Cloud SDK (`gcloud`)

### Backend Setup
1. Navigate to the `backend` directory.
2. Create a virtual environment and activate it.
3. Install dependencies: `pip install -r requirements.txt`.
4. Run the server: `uvicorn app.main:app --reload --port 8080`.

### Frontend Setup
1. Navigate to the `frontend` directory.
2. Install dependencies: `npm install`.
3. Run the dev server: `npm run dev`.
   - The Vite dev server is configured to proxy `/api` requests to `http://localhost:8080`.

### Building for Production
To update the UI served by the backend:
1. Navigate to the `frontend` directory.
2. Run `npm run build`.
   - This will build the frontend and automatically copy the assets to `backend/app/static/`.

---

## Deployment to GCP

Workstation Lite is designed to be deployed to **Google Cloud Run** with minimal setup.

### Steps

1. **Authenticate with GCP**:
   Ensure you are authenticated with the correct project:
   ```bash
   gcloud auth login
   gcloud config set project <YOUR_PROJECT_ID>
   ```

2. **Deploy**:
   Run the provided deployment script from the project root:
   ```bash
   ./deploy.sh [SERVICE_NAME] [REGION]
   ```
   `SERVICE_NAME` defaults to `workstation-lite` and `REGION` defaults to `us-central1`. You can also set `PROJECT_ID`, `SERVICE_NAME`, and `REGION` as environment variables instead of positional arguments. Run `./deploy.sh --help` for usage.

   This script will:
   - Detect your current GCP project (from `PROJECT_ID` env var or `gcloud config`).
   - **Automatically grant required IAM roles** to the Cloud Build and Cloud Run service accounts (requires the deploying user to have `resourcemanager.projects.setIamPolicy` on the project).
   - Use **Cloud Build** to build the container image from the local `Dockerfile`.
   - Deploy the image to **Cloud Run** as a service named `workstation-lite`.
   - Configure the service to require authentication (`--no-allow-unauthenticated`).

### Accessing the Application

Because the Cloud Run service is secured and does not allow unauthenticated access, you cannot access it directly via the public URL without passing an authentication token.

To access the application locally for administration:
1. Run the Cloud Run proxy command:
   ```bash
   gcloud run services proxy workstation-lite --region us-central1 --port 3333
   ```
2. Open your browser and navigate to `http://localhost:3333`.

---

## Important Notes & Gotchas

- **Segfault Fix**: A known issue with GCP client libraries causing segmentation faults on module load is handled in `backend/app/main.py` by setting specific environment variables (`CLOUDSDK_CONTEXT_AWARE_USE_CLIENT_CERTIFICATE=false` and `GOOGLE_API_USE_CLIENT_CERTIFICATE=false`). Do not remove or move these lines.
