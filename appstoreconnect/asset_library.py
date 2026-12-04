"""App Asset Library v1 endpoints. Return JSON:API resource dictionaries.

Unlike the deprecated screenshot API, committing an image has no checksum.
"""
from urllib.parse import quote, urlencode, urljoin, urlsplit


def _id(value):
    return quote(str(getattr(value, 'id', value)), safe='')


def _relation(resource_type, resource_id):
    return {'data': {'type': resource_type, 'id': str(getattr(resource_id, 'id', resource_id))}}


class AssetLibraryMixin:
    def _library_call(self, path, method='GET', data=None):
        from api import BASE_API, HttpMethod
        url = urljoin(BASE_API, path)
        if urlsplit(url).netloc != urlsplit(BASE_API).netloc or urlsplit(url).scheme != 'https':
            raise ValueError('Unexpected asset library API pagination destination')
        return self._api_call(url, getattr(HttpMethod, method), data)

    def _library_list(self, path, params=None):
        if params:
            path += '?' + urlencode({k: ','.join(v) if isinstance(v, (list, tuple)) else v
                                     for k, v in params.items() if v is not None})
        seen = set()
        while path:
            if path in seen:
                raise ValueError('Repeated asset library pagination link')
            seen.add(path)
            payload = self._library_call(path)
            yield from payload['data']
            path = payload.get('links', {}).get('next')

    def read_app_asset_library(self, app_id):
        return self._library_call('/v1/apps/' + _id(app_id) + '/assetLibrary')['data']

    def list_app_asset_library_ref_data(self):
        return self._library_list('/v1/appAssetLibraryRefData')

    def list_app_asset_library_images(self, library_id, reference_name=None):
        return self._library_list('/v1/appAssetLibraries/' + _id(library_id) + '/images',
                                  {'filter[referenceName]': reference_name, 'limit': 200})

    def create_app_asset_library_image(self, library_id, file_name, file_size, reference_name=None):
        attrs = {'fileName': file_name, 'fileSize': file_size,
                 'category': 'APP_SCREENSHOTS_AND_PREVIEWS'}
        if reference_name is not None:
            attrs['referenceName'] = reference_name
        return self._library_call('/v1/appAssetLibraryImages', 'POST', {'data': {
            'type': 'appAssetLibraryImages', 'attributes': attrs,
            'relationships': {'assetLibrary': _relation('appAssetLibraries', library_id)}}})['data']

    def read_app_asset_library_image(self, image_id):
        return self._library_call('/v1/appAssetLibraryImages/' + _id(image_id))['data']

    def commit_app_asset_library_image(self, image_id):
        return self._library_call('/v1/appAssetLibraryImages/' + _id(image_id), 'PATCH', {'data': {
            'type': 'appAssetLibraryImages', 'id': str(image_id),
            'attributes': {'uploaded': True}}})['data']

    def read_app_asset_library_localization_version(self, localization_id):
        payload = self._library_call('/v1/appStoreVersionLocalizations/' + _id(localization_id)
                                     + '?include=appStoreVersion')
        version_id = payload['data'].get('relationships', {}).get('appStoreVersion', {}).get('data', {}).get('id')
        if not version_id:
            raise ValueError('Missing parent App Store version for localization')
        for item in payload.get('included', []):
            if item.get('type') == 'appStoreVersions' and item['id'] == version_id:
                return item
        return self._library_call('/v1/appStoreVersions/' + _id(version_id))['data']

    def list_app_asset_library_placements(self, localization_id, placement_group=None):
        return self._library_list('/v1/appStoreVersionLocalizations/' + _id(localization_id) + '/placements',
                                  {'filter[placementGroup]': placement_group,
                                   'sort': 'placementGroupPosition', 'include': 'image', 'limit': 200})

    def create_app_asset_library_placement(self, localization_id, placement_group, image_id):
        return self._library_call('/v1/appAssetLibraryPlacements', 'POST', {'data': {
            'type': 'appAssetLibraryPlacements',
            'attributes': {'placementType': 'APP_SCREENSHOT', 'placementGroup': placement_group},
            'relationships': {'image': _relation('appAssetLibraryImages', image_id),
                              'appStoreVersionLocalization': _relation('appStoreVersionLocalizations', localization_id)}}})['data']

    def delete_app_asset_library_placement(self, placement_id):
        self._library_call('/v1/appAssetLibraryPlacements/' + _id(placement_id), 'DELETE')

    def order_app_asset_library_placements(self, localization_id, placement_group, placement_ids):
        return self._library_call('/v1/appAssetLibraryPlacementOrderingRequests', 'POST', {'data': {
            'type': 'appAssetLibraryPlacementOrderingRequests',
            'attributes': {'placementGroup': placement_group},
            'relationships': {
                'appStoreVersionLocalization': _relation('appStoreVersionLocalizations', localization_id),
                'orderedPlacements': {'data': [{'type': 'appAssetLibraryPlacements', 'id': str(p)}
                                               for p in placement_ids]}}}})['data']
