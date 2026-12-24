"""Byte-level checks for exported SocketCAN frames."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pcap_export import create_can_epb, export_synthetic_trace

class PcapExportTests(unittest.TestCase):
    def test_socketcan_header_and_payload(self):
        for fd, ext, ident, payload in ((False, False, 0x123, b"abc"),
                                       (True, True, 0x12345678, bytes(range(16))),
                                       (True, False, 0x456, b"")):
            with self.subTest(fd=fd, ext=ext):
                block = create_can_epb(1, (1<<32)+7, ident, payload, fd, ext)
                kind, length, interface, hi, lo, caplen, origlen = struct.unpack_from("<7I", block)
                self.assertEqual((kind, length, interface, hi, lo), (6, len(block), 1, 1, 7))
                self.assertEqual((caplen, origlen), (8+len(payload),)*2)
                self.assertEqual(struct.unpack_from(">I", block, 28)[0],
                                 ident | (0x80000000 if ext else 0))
                self.assertEqual(block[32:36], bytes([len(payload), 5 if fd else 0, 0, 0]))
                self.assertEqual(block[36:36+len(payload)], payload)
                self.assertEqual(struct.unpack_from("<I", block, length-4)[0], length)

    def test_rejects_out_of_range_length_and_identifiers(self):
        for ident, data, fd, ext in ((0x800,b"",False,False),(-1,b"",True,True),
                (0x20000000,b"",True,True),(0,b"x"*9,False,False),(0,b"x"*65,True,False)):
            with self.subTest(ident=ident, length=len(data)), self.assertRaises(ValueError):
                create_can_epb(0,0,ident,data,fd,ext)

    def test_unsigned_timestamp_does_not_silently_wrap(self):
        for timestamp in (-1, 1 << 64, (1 << 64) + 7):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(ValueError, "timestamp"):
                create_can_epb(0, timestamp, 0, b"")
        for timestamp in (0, (1 << 64) - 1):
            block = create_can_epb(0, timestamp, 0, b"")
            high, low = struct.unpack_from("<II", block, 12)
            self.assertEqual((high << 32) | low, timestamp)

    def test_export_contains_40_complete_fd_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"trace.pcapng"
            export_synthetic_trace(path)
            data=path.read_bytes()
        off=count=0
        while off<len(data):
            kind,size=struct.unpack_from("<II",data,off)
            self.assertEqual(size%4,0)
            self.assertEqual(struct.unpack_from("<I",data,off+size-4)[0],size)
            if kind==6:
                count+=1
                self.assertTrue(data[off+33] & 4)
                caplen=struct.unpack_from("<I",data,off+20)[0]
                self.assertEqual(caplen,8+data[off+32])
            off+=size
        self.assertEqual((off,count),(len(data),40))

if __name__=="__main__":
    unittest.main()
