import hashlib, json, tempfile, unittest
from pathlib import Path, PurePosixPath
from test_direct_receiver import receiver, BASE

class P06ReceiverTest(unittest.TestCase):
    def test_second_receiver_cannot_steal_same_port(self):
        server=receiver.Receiver('chrome-extension://'+'a'*32,'b'*40,port=0)
        try:
            with self.assertRaises(OSError):
                receiver.Receiver('chrome-extension://'+'a'*32,'c'*40,port=server.server.server_port)
        finally:server.close()
    def test_originals_survive_receiver_shutdown_and_have_hash_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=receiver.Receiver('chrome-extension://'+'a'*32,'b'*40,port=0,import_root=tmp)
            jid='11111111-1111-1111-1111-111111111111'
            folder=server.root/jid;folder.mkdir()
            raw=(BASE/'demo/sample-triangle.glb').read_bytes()
            model=folder/'payload.glb';model.write_bytes(raw)
            digest=hashlib.sha256(raw).hexdigest()
            saved=server.preserve(jid,model,digest,'example.test')
            server.jobs[jid]=dict(status='done',**saved)
            server.write_receipt(jid);server.release(jid);server.close()
            self.assertEqual(Path(saved['model_path']).read_bytes(),raw)
            self.assertEqual(saved['files'][0]['sha256'],digest)
            self.assertEqual(json.loads((Path(saved['originals_dir'])/'receipt.json').read_text())['status'],'done')

    def test_accessors_cannot_read_past_declared_view(self):
        doc=dict(asset={'version':'2.0'},buffers=[{'byteLength':12}],bufferViews=[{'buffer':0,'byteLength':12}],
                 accessors=[{'bufferView':0,'componentType':5126,'type':'VEC3','count':2}])
        with self.assertRaisesRegex(ValueError,'Accessor outside'):
            receiver.validate_gltf(doc,PurePosixPath('.'),set())
        doc['accessors'][0]['count']=1
        receiver.validate_gltf(doc,PurePosixPath('.'),set())

    def test_compressed_codecs_are_explicit_hold(self):
        for codec in ['KHR_draco_mesh_compression','EXT_meshopt_compression','KHR_texture_basisu']:
            with self.subTest(codec=codec),self.assertRaisesRegex(ValueError,'HOLD'):
                receiver.validate_gltf({'asset':{'version':'2.0'},'extensionsRequired':[codec]},PurePosixPath('.'),set())

    def test_encoded_windows_paths_are_rejected(self):
        for name in ['C%3a/secret.png','a%5c..%5csecret.png','%2e%2e/secret.png']:
            with self.subTest(name=name),self.assertRaises(ValueError):receiver.relative(name)
