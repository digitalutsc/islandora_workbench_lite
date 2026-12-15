"""unittest tests for digitalutsc patches for Islandora Media Nodes, 
requires a running Islandora instance at https://islandora.io
"""

import csv
import sys
import os
from ruamel.yaml import YAML
import subprocess
import requests
import json
import unittest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class IslandoraMediaNodesTestCase(unittest.TestCase):
    create_config_file: str = None
    add_media_config_file: str = None

    def setUp(self):
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        self.create_config_file_path = os.path.join(
            self.current_dir, "assets", "create_media_nodes_test", self.create_config_file
        )
        if self.add_media_config_file:
            self.add_media_config_file_path = os.path.join(
                self.current_dir, "assets", "create_media_nodes_test", self.add_media_config_file
            )

        yaml = YAML()
        with open(self.create_config_file_path, "r") as f:
            config_file_contents = f.read()
        config_data = yaml.load(config_file_contents)
        config = {}
        for k, v in config_data.items():
            config[k] = v
        self.islandora_host = config["host"]

        self.create_cmd = ["./workbench", "--config", self.create_config_file_path]
        self.add_media_cmd = ["./workbench", "--config", self.add_media_config_file_path] if self.add_media_config_file else None

        self.temp_dir = "/tmp"
        self.nids = []
        self.mids = []
        self.val_to_check = None

    def tearDown(self):
        for mid in self.mids:
            quick_delete_media_cmd = [
                "./workbench",
                "--config",
                self.create_config_file_path,
                "--quick_delete_media",
                self.islandora_host + "/media/" + str(mid),
            ]
            quick_delete_media_cmd_output = subprocess.check_output(quick_delete_media_cmd)

        for nid in self.nids:
            quick_delete_node_cmd = [
                "./workbench",
                "--config",
                self.create_config_file_path,
                "--quick_delete_node",
                self.islandora_host + "/node/" + str(nid),
            ]
            quick_delete_node_cmd_output = subprocess.check_output(quick_delete_node_cmd)

        preprocessed_csv_paths = [os.path.join(self.temp_dir, "create.csv.preprocessed"), os.path.join(self.temp_dir, "add_media.csv.preprocessed")]
        for preprocessed_csv_path in preprocessed_csv_paths:
            if os.path.exists(preprocessed_csv_path):
                os.remove(preprocessed_csv_path)
            
        rollback_file_path = os.path.join(
            self.current_dir, "assets", "create_media_nodes_test", "rollback.csv"
        )
        if os.path.exists(rollback_file_path):
            os.remove(rollback_file_path)

    def _get_nids_from_output(self, output):
        """Parse node IDs from workbench 'created at' output lines."""
        nids = []
        for line in output.splitlines():
            if "created at" in line:
                nid = line.rsplit("/", 1)[-1]
                nid = nid.strip(".")
                nids.append(nid)
        return nids

    def _check_node_media_count(self, node_id):
        """GET the node and assert field_islandora_object_media length matches self.val_to_check."""
        node_url = self.islandora_host + "/node/" + str(node_id) + "?_format=json"
        node_response = requests.get(node_url, verify=False)
        node_json = json.loads(node_response.text)
        field_islandora_object_media = node_json["field_islandora_object_media"]
        self.assertEqual(len(field_islandora_object_media), self.val_to_check)
        return field_islandora_object_media

    def _assert_media_no_field_media_of(self, mid):
        """GET a media entity and assert it has no redundant field_media_of field."""
        media_url = self.islandora_host + "/media/" + str(mid) + "?_format=json"
        media_response = requests.get(media_url, verify=False)
        media_json = json.loads(media_response.text)
        self.assertFalse("field_media_of" in media_json, f"Media node {mid} has redundant 'field_media_of' field.")

    def _write_add_media_csv(self, node_id):
        """Write the add_media.csv test fixture for a given node ID."""
        add_media_csv = os.path.join(
            self.current_dir, "assets", "create_media_nodes_test", "add_media.csv"
        )
        with open(add_media_csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["node_id", "file", "preservation"])
            w.writerow([node_id, "metropolis_maria_robot.png", "metropolis_maria_robot_preservation.png"])


class TestCreateNodeWithMedia(IslandoraMediaNodesTestCase):
    create_config_file = "create.yml"

    def test_create_node_with_media(self):
        requests.packages.urllib3.disable_warnings()
        create_output = subprocess.check_output(self.create_cmd)
        create_output = create_output.decode().strip()

        self.nids = self._get_nids_from_output(create_output)

        self.assertEqual(len(self.nids), 1)

        self.val_to_check = 1
        field_islandora_object_media = self._check_node_media_count(self.nids[0])
        self.mids = [media["target_id"] for media in field_islandora_object_media]

        for mid in self.mids:
            self._assert_media_no_field_media_of(mid)


class TestAddMediaWithAppending(IslandoraMediaNodesTestCase):
    create_config_file = "create_nodes_only.yml"
    add_media_config_file = "add_media_with_appending.yml"

    def test_add_media_with_appending(self):
        requests.packages.urllib3.disable_warnings()
        create_output = subprocess.check_output(self.create_cmd)
        create_output = create_output.decode().strip()

        self.nids = self._get_nids_from_output(create_output)

        self.assertEqual(len(self.nids), 1)

        self.val_to_check = 0
        self._check_node_media_count(self.nids[0])

        self._write_add_media_csv(self.nids[0])

        add_media_output = subprocess.check_output(self.add_media_cmd)
        add_media_output = add_media_output.decode().strip()

        self.val_to_check = 2
        field_islandora_object_media = self._check_node_media_count(self.nids[0])
        self.mids = [media["target_id"] for media in field_islandora_object_media]

        for mid in self.mids:
            self._assert_media_no_field_media_of(mid)


class TestAddMediaWithoutAppending(IslandoraMediaNodesTestCase):
    create_config_file = "create_nodes_only.yml"
    add_media_config_file = "add_media_without_appending.yml"
        
    def test_add_media_without_appending(self):
        requests.packages.urllib3.disable_warnings()
        create_output = subprocess.check_output(self.create_cmd)
        create_output = create_output.decode().strip()

        self.nids = self._get_nids_from_output(create_output)

        self.assertEqual(len(self.nids), 1)

        self.val_to_check = 0
        self._check_node_media_count(self.nids[0])

        self._write_add_media_csv(self.nids[0])

        add_media_output = subprocess.check_output(self.add_media_cmd)
        add_media_output = add_media_output.decode().strip()

        self.val_to_check = 1
        field_islandora_object_media = self._check_node_media_count(self.nids[0])
        self.mids = [media["target_id"] for media in field_islandora_object_media]

        for mid in self.mids:
            self._assert_media_no_field_media_of(mid)


if __name__ == "__main__":
    unittest.main()
