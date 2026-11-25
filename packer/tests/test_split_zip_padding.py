# PEANUTS(upstream-candidate): Exercise the stored-member padding and Viper fallback.
import io
import struct
import unittest
import zipfile

from packer.tests.test_split_gzip import ss


class ZipPadding(unittest.TestCase):
    def stored(self, payload, stored):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            archive.writestr('shader.bin', payload)
        data = bytearray(stream.getvalue())
        central = data.index(b'PK\x01\x02')
        end = data.index(b'PK\x05\x06')
        struct.pack_into('<I', data, 18, len(stored))
        struct.pack_into('<I', data, central + 20, len(stored))
        offset = 30 + len('shader.bin')
        struct.pack_into('<I', data, end + 16, offset + len(stored))
        data[offset:central] = stored
        return data

    def test_stored_prefix_must_match_crc(self):
        payload = b'shader'
        data = self.stored(payload, payload + b'\0' * 8)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(ss.zip_member(archive, 'shader.bin'), payload)
        data[30 + len('shader.bin')] ^= 1
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            with self.assertRaisesRegex(SystemExit, 'LZ4 chunk'):
                ss.zip_member(archive, 'shader.bin')

    def test_expanding_viper_chunk_is_not_padding(self):
        from packer.tests.test_split_viper import member, vzip

        payload = b'synthetic payload'
        entry = member('chained', payload)
        self.assertGreater(len(entry[1]), len(payload))
        with zipfile.ZipFile(io.BytesIO(vzip([entry]))) as archive:
            self.assertEqual(ss.zip_member(archive, 'chained'), payload)

    def test_viper_chunk_fallback(self):
        import lz4.block

        payload = b'shader' * 64
        compressed = lz4.block.compress(payload, store_size=False)
        member = self.stored(payload, struct.pack('<I', len(compressed)) + compressed)
        with zipfile.ZipFile(io.BytesIO(member)) as archive:
            self.assertEqual(ss.zip_member(archive, 'shader.bin'), payload)
