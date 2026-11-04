package main

import (
    "bytes"
    "encoding/binary"
    "encoding/json"
    "os"
    "path/filepath"
    "testing"
)
func makePacket(cmd string) []byte {
    msg,_:=json.Marshal(request{Cmd:cmd}); b:=make([]byte,4+len(msg));binary.LittleEndian.PutUint32(b[:4],uint32(len(msg)));copy(b[4:],msg);return b
}
func readPacket(t *testing.T,b []byte) response {
    t.Helper(); if len(b)<4 {t.Fatal("no header")};n:=int(binary.LittleEndian.Uint32(b[:4]));if n!=len(b)-4 {t.Fatalf("length=%d bytes=%d",n,len(b)-4)}
    var x response;if err:=json.Unmarshal(b[4:],&x);err!=nil{t.Fatal(err)};return x
}
func TestBootstrapAuthorized(t *testing.T) {
    p:=filepath.Join(t.TempDir(),"pair.json")
    origin:="chrome-extension://"+"aabbccddeeffgghhiijjkkllmmnnoopp"
    token:="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_123456789"
    raw,_:=json.Marshal(pair{Origin:origin,Token:token});if err:=os.WriteFile(p,raw,0600);err!=nil{t.Fatal(err)}
    out:=new(bytes.Buffer)
    if err:=handle(bytes.NewReader(makePacket("bootstrap")),out,[]string{origin+"/","--parent-window=123"},p);err!=nil{t.Fatal(err)}
    x:=readPacket(t,out.Bytes());if !x.OK||x.Token!=token{t.Fatalf("unexpected: %+v",x)}
    out.Reset();if err:=handle(bytes.NewReader(makePacket("bootstrap")),out,[]string{"chrome-extension://"+"a"[0:1]+"b"[0:1]+"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},p);err!=nil{t.Fatal(err)}
    if readPacket(t,out.Bytes()).OK {t.Fatal("other extension received token")}
}
func TestRefuseWebsiteAndOtherCommands(t *testing.T){
 p:=filepath.Join(t.TempDir(),"pair.json")
 for _,spec:=range []struct{cmd string;args []string}{{"bootstrap",[]string{"https://website.test"}},{"install",[]string{"chrome-extension://"+"aabbccddeeffgghhiijjkkllmmnnoopp"}}}{
 out:=new(bytes.Buffer);if err:=handle(bytes.NewReader(makePacket(spec.cmd)),out,spec.args,p);err!=nil{t.Fatal(err)}
 if readPacket(t,out.Bytes()).OK {t.Fatal("accepted invalid caller/command")}
 }
}
func TestMessageBounds(t *testing.T){
 raw:=[]byte{0xff,0xff,0xff,0x7f};if err:=handle(bytes.NewReader(raw),new(bytes.Buffer),nil,"none");err==nil{t.Fatal("accepted oversized input")}
}
