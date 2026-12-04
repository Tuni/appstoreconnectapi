import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'appstoreconnect'))
from api import Api, HttpMethod, BASE_API


class AssetLibraryTests(unittest.TestCase):
    def setUp(self):
        self.api = Api.__new__(Api)
        self.api.submit_stats = False
        self.api._api_call = Mock(return_value={'data': {'id': 'resource'}})

    def test_reservation_is_in_library_not_screenshot_set(self):
        self.api.create_app_asset_library_image('library', 'outer.png', 123, 'digest')
        url, method, payload = self.api._api_call.call_args.args
        self.assertEqual((url, method), (BASE_API + '/v1/appAssetLibraryImages', HttpMethod.POST))
        self.assertEqual(payload['data']['attributes'], {
            'fileName': 'outer.png', 'fileSize': 123,
            'category': 'APP_SCREENSHOTS_AND_PREVIEWS', 'referenceName': 'digest'})
        self.assertEqual(payload['data']['relationships'], {'assetLibrary': {
            'data': {'type': 'appAssetLibraries', 'id': 'library'}}})

    def test_commit_has_only_uploaded_not_legacy_checksum(self):
        self.api.commit_app_asset_library_image('image')
        self.assertEqual(self.api._api_call.call_args.args[2], {'data': {
            'type': 'appAssetLibraryImages', 'id': 'image', 'attributes': {'uploaded': True}}})

    def test_placement_targets_exact_version_localization(self):
        self.api.create_app_asset_library_placement('loc', 'runtime-group', 'image')
        data = self.api._api_call.call_args.args[2]['data']
        self.assertEqual(data['attributes'], {'placementType': 'APP_SCREENSHOT', 'placementGroup': 'runtime-group'})
        self.assertEqual(data['relationships'], {
            'image': {'data': {'type': 'appAssetLibraryImages', 'id': 'image'}},
            'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': 'loc'}}})

    def test_parent_version_is_read_from_exact_localization(self):
        version = {'id': 'version', 'type': 'appStoreVersions',
                   'attributes': {'appStoreState': 'PREPARE_FOR_SUBMISSION'}}
        self.api._api_call.return_value = {
            'data': {'relationships': {'appStoreVersion': {'data': {'id': 'version'}}}},
            'included': [version]}
        self.assertEqual(self.api.read_app_asset_library_localization_version('loc'), version)
        self.assertEqual(self.api._api_call.call_args.args[0],
                         BASE_API + '/v1/appStoreVersionLocalizations/loc?include=appStoreVersion')

    def test_missing_parent_link_fails_closed(self):
        self.api._api_call.return_value = {'data': {'relationships': {}}}
        with self.assertRaisesRegex(ValueError, 'Missing parent'):
            self.api.read_app_asset_library_localization_version('loc')

    def test_order_request_is_per_group_and_localization(self):
        self.api.order_app_asset_library_placements('loc', 'group', ['second', 'first'])
        url, method, payload = self.api._api_call.call_args.args
        self.assertEqual(url, BASE_API + '/v1/appAssetLibraryPlacementOrderingRequests')
        rels = payload['data']['relationships']
        self.assertEqual([x['id'] for x in rels['orderedPlacements']['data']], ['second', 'first'])
        self.assertEqual(rels['appStoreVersionLocalization']['data']['id'], 'loc')

    def test_paginated_images_and_filter_encoding(self):
        self.api._api_call.side_effect = [
            {'data': [{'id': 'a'}], 'links': {'next': BASE_API + '/v1/next?cursor=2'}},
            {'data': [{'id': 'b'}], 'links': {}}]
        self.assertEqual(list(self.api.list_app_asset_library_images('lib', 'x & y')), [{'id': 'a'}, {'id': 'b'}])
        query = parse_qs(urlsplit(self.api._api_call.call_args_list[0].args[0]).query)
        self.assertEqual(query['filter[referenceName]'], ['x & y'])
        self.assertEqual(self.api._api_call.call_count, 2)

    def test_foreign_pagination_link_never_receives_jwt(self):
        self.api._api_call.return_value = {'data': [], 'links': {'next': 'https://other.example/steal'}}
        with self.assertRaises(ValueError):
            list(self.api.list_app_asset_library_ref_data())
        self.assertEqual(self.api._api_call.call_count, 1)

    def test_delete_placement_does_not_delete_image(self):
        self.api.delete_app_asset_library_placement('placement')
        self.api._api_call.assert_called_once_with(BASE_API + '/v1/appAssetLibraryPlacements/placement',
                                                  HttpMethod.DELETE, None)

    def test_localization_placements_preserve_apple_order(self):
        self.api._api_call.return_value = {'data': [{'id': 'a'}, {'id': 'b'}]}
        self.assertEqual([x['id'] for x in self.api.list_app_asset_library_placements('loc', 'group')], ['a', 'b'])
        query = parse_qs(urlsplit(self.api._api_call.call_args.args[0]).query)
        self.assertEqual(query['sort'], ['placementGroupPosition'])
        self.assertEqual(query['include'], ['image'])
        self.assertNotIn('filter[placementType]', query)  # ordering also includes previews


if __name__ == '__main__':
    unittest.main()
