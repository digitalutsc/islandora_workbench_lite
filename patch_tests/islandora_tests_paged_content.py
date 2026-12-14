"""unittest tests for digitalutsc patches for Islandora Paged Content, 
requires a running Islandora instance at https://islandora.io
"""

import sys
import os
from ruamel.yaml import YAML
import subprocess
import requests
import json
import unittest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestCreatePagedContent(unittest.TestCase):

    def setUp(self):
        self.current_dir = os.path.dirname(os.path.abspath(__file__))
        self.create_config_file_path = os.path.join(
            self.current_dir, "assets", "create_paged_content_test", "create.yml"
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

        self.temp_dir = "/tmp"

    def test_create_paged_content(self):
        requests.packages.urllib3.disable_warnings()
        self.nids = list()
        create_output = subprocess.check_output(self.create_cmd)
        create_output = create_output.decode().strip()

        # Write a file to the system's temp directory containing the node IDs of the
        # nodes created during this test so they can be deleted in tearDown().
        create_lines = create_output.splitlines()
        for line in create_lines:
            if "created at" in line:
                nid = line.rsplit("/", 1)[-1]
                nid = nid.strip(".")
                self.nids.append(nid)

        self.assertEqual(len(self.nids), 9)

        # Test a page object's 'field_member_of' or 'field_part_of' value to see if it matches
        # its parent's node ID, for Image and Page objects respectively. In this test, the last 
        # paged content object's node ID will be the seventh node ID in nids (the previous six 
        # were for the two paged content object plus its two Image model pages). Note: the
        # metadata.csv file used to create the paged content and page objects
        # uses hard-coded term IDs from the Islandora Models taxonomy as used
        # in the Islandora Playbook. If they change or are different in the
        # Islandora this test is running against, this test will fail.
        image_parent_node_id_to_test = self.nids[3]
        image_child_node_id_to_test = self.nids[5]

        page_parent_node_id_to_test = self.nids[6]
        page_child_node_id_to_test = self.nids[8]

        image_node_url = (
            self.islandora_host + "/node/" + image_child_node_id_to_test + "?_format=json"
        )
        page_node_url = (
            self.islandora_host + "/node/" + page_child_node_id_to_test + "?_format=json"
        )
        image_response = requests.get(image_node_url, verify=False)
        image_node_json = json.loads(image_response.text)
        page_response = requests.get(page_node_url, verify=False)
        page_node_json = json.loads(page_response.text)

        field_member_of = image_node_json["field_member_of"][0]["target_id"]
        field_part_of = page_node_json["field_part_of"][0]["target_id"]

        self.assertEqual(int(image_parent_node_id_to_test), field_member_of)
        self.assertEqual(int(page_parent_node_id_to_test), field_part_of)

    def tearDown(self):
        for nid in self.nids:
            quick_delete_cmd = [
                "./workbench",
                "--config",
                self.create_config_file_path,
                "--quick_delete_node",
                self.islandora_host + "/node/" + nid,
            ]
            quick_delete_output = subprocess.check_output(quick_delete_cmd)
    
        preprocessed_csv_path = os.path.join(self.temp_dir, "metadata.csv.preprocessed")
        if os.path.exists(preprocessed_csv_path):
            os.remove(preprocessed_csv_path)
    
        rollback_file_path = os.path.join(
            self.current_dir, "assets", "create_paged_content_test", "rollback.csv"
        )
        if os.path.exists(rollback_file_path):
            os.remove(rollback_file_path)

if __name__ == "__main__":
    unittest.main()