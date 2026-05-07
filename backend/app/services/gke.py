from google.cloud import container_v1
from google.cloud import compute_v1
from google.cloud import resourcemanager_v3
from google.api_core import exceptions
import logging

logger = logging.getLogger(__name__)

class GKEManager:
    def __init__(self):
        self.client = container_v1.ClusterManagerClient()
        self.networks_client = compute_v1.NetworksClient()
        self.subnetworks_client = compute_v1.SubnetworksClient()
        self.projects_client = resourcemanager_v3.ProjectsClient()

    def check_cluster_exists(self, project_id: str, region: str, cluster_name: str) -> bool:
        return self.get_cluster_status(project_id, region, cluster_name) != "NOT_FOUND"

    def get_cluster_status(self, project_id: str, region: str, cluster_name: str) -> str:
        name = f"projects/{project_id}/locations/{region}/clusters/{cluster_name}"
        try:
            cluster = self.client.get_cluster(request={"name": name})
            return cluster.status.name
        except exceptions.NotFound:
            return "NOT_FOUND"
        except exceptions.InvalidArgument as e:
            # GKE API returns 400 "no network named 'default'" when getting a non-existent cluster
            # in a project without a default network.
            if "has no network named \"default\"" in str(e):
                logger.info(f"Cluster {cluster_name} not found (project has no default network)")
                return "NOT_FOUND"
            raise e
        except Exception as e:
            logger.error(f"Error getting cluster status: {e}")
            raise e

    def _get_project_number(self, project_id: str) -> str:
        """Fetch project number using Resource Manager SDK."""
        try:
            name = f"projects/{project_id}"
            project = self.projects_client.get_project(name=name)
            # project.name is 'projects/12345...', we want the '12345' part
            return project.name.split('/')[-1]
        except Exception as e:
            logger.error(f"Error fetching project number for {project_id}: {e}")
            raise e

    def _ensure_node_service_account_role(self, project_id: str):
        """Grant the default Compute Engine service account the required
        roles/container.defaultNodeServiceAccount role."""
        try:
            project_number = self._get_project_number(project_id)
            sa = f"{project_number}-compute@developer.gserviceaccount.com"
            
            # Note: Modifying project IAM policy via SDK is complex and requires read-modify-write.
            # For now, we rely on the fact that deploy.sh already grants necessary roles to this SA.
            # We keep this as a placeholder or log a reminder.
            logger.info(f"Ensuring {sa} has required node roles (handled by deploy.sh)")
        except Exception as e:
            logger.warning(f"Failed to ensure node service account role: {e}")

    def _ensure_network(self, project_id: str, network_name: str, region: str):
        """Checks if a network exists, returns the network and a suitable subnet using Compute SDK."""
        try:
            logger.info(f"Checking for network {network_name} in project {project_id}...")
            
            # Check if network exists
            try:
                network = self.networks_client.get(project=project_id, network=network_name)
                logger.info(f"Network {network_name} found.")
            except exceptions.NotFound:
                logger.warning(f"Network {network_name} not found. Will rely on GKE defaults.")
                return None, None

            # Get the first subnet in the specified region for this network
            logger.info(f"Checking for subnets in {region} for network {network_name}...")
            subnets = self.subnetworks_client.list(project=project_id, region=region)
            
            subnet_name = None
            for subnet in subnets:
                # subnet.network is a full URL, we check if our network name is in it
                if network_name in subnet.network:
                    subnet_name = subnet.name
                    break
            
            if not subnet_name:
                logger.warning(f"No subnet found for network {network_name} in region {region}")
                return network_name, None
            
            logger.info(f"Found subnet: {subnet_name}")
            return network_name, subnet_name
        except Exception as e:
            logger.error(f"Error ensuring network/subnet via SDK: {e}")
            return None, None

    def create_autopilot_cluster(self, project_id: str, region: str, cluster_name: str):
        parent = f"projects/{project_id}/locations/{region}"
        
        # Try to use 'workstation-vpc' if it exists, otherwise fallback to GKE defaults
        network, subnet = self._ensure_network(project_id, "workstation-vpc", region)
        
        logger.info(f"Creating autopilot cluster with network={network}, subnet={subnet}")

        cluster_config = {
            "name": cluster_name,
            "autopilot": container_v1.Autopilot(enabled=True)
        }
        
        if network:
            cluster_config["network"] = network
            if subnet:
                cluster_config["subnetwork"] = subnet
        
        cluster = container_v1.Cluster(**cluster_config)
        
        try:
            # This is a long-running operation
            operation = self.client.create_cluster(request={"parent": parent, "cluster": cluster})
            self._ensure_node_service_account_role(project_id)
            return operation
        except Exception as e:
            logger.error(f"Error creating autopilot cluster: {e}")
            raise e

    def delete_cluster(self, project_id: str, region: str, cluster_name: str):
        name = f"projects/{project_id}/locations/{region}/clusters/{cluster_name}"
        try:
            operation = self.client.delete_cluster(request={"name": name})
            return operation
        except Exception as e:
            logger.error(f"Error deleting cluster: {e}")
            raise e
