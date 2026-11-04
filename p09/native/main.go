// Mesh Scout Native Messaging Host. No network access and no Blender process control.
// Chrome starts this executable per message and restricts the caller to the installed extension ID.
package main

import (
    "encoding/binary"
    "encoding/json"
    "errors"
    "fmt"
    "io"
    "os"
    "path/filepath"
    "regexp"
    "strings"
)

const maxMessage = 4096
var tokenPattern = regexp.MustCompile(`^[A-Za-z0-9_-]{32,128}$`)
var idPattern = regexp.MustCompile(`^chrome-extension://[a-p]{32}$`)

type pair struct {
    Origin string `json:"origin"`
    Token string `json:"token"`
}

type request struct { Cmd string `json:"cmd"` }
type response struct {
    OK bool `json:"ok"`
    Token string `json:"token,omitempty"`
    Error string `json:"error,omitempty"`
    Version string `json:"version,omitempty"`
}

func handle(reader io.Reader, writer io.Writer, arguments []string, configPath string) error {
    var header [4]byte
    if _, err := io.ReadFull(reader, header[:]); err != nil { return err }
    length := binary.LittleEndian.Uint32(header[:])
    if length == 0 || length > maxMessage { return errors.New("invalid native message size") }
    raw := make([]byte, int(length))
    if _, err := io.ReadFull(reader, raw); err != nil { return err }
    var command request
    if err := json.Unmarshal(raw, &command); err != nil { return err }

    result := response{OK:false, Version:"0.9.0"}
    if command.Cmd != "bootstrap" {
        result.Error = "unsupported command"
        return writeResponse(writer, result)
    }
    origin := ""
    for _, arg := range arguments {
        arg = strings.TrimSuffix(arg, "/")
        if idPattern.MatchString(arg) { origin=arg; break }
    }
    if origin == "" {
        result.Error = "invalid caller origin"
        return writeResponse(writer,result)
    }
    data,err:=os.ReadFile(configPath)
    if err!=nil { result.Error="Mesh Scout Setup has not configured the bridge"; return writeResponse(writer,result) }
    var cfg pair
    if err=json.Unmarshal(data,&cfg);err!=nil || !idPattern.MatchString(cfg.Origin) || !tokenPattern.MatchString(cfg.Token) {
        result.Error="invalid local bridge configuration"
        return writeResponse(writer,result)
    }
    if cfg.Origin!=origin { result.Error="extension origin rejected"; return writeResponse(writer,result) }
    result.OK=true;result.Token=cfg.Token
    return writeResponse(writer,result)
}

func writeResponse(writer io.Writer, value response) error {
    bytes,err:=json.Marshal(value);if err!=nil{return err}
    if len(bytes)>maxMessage{return errors.New("response too large")}
    var hdr [4]byte
    binary.LittleEndian.PutUint32(hdr[:],uint32(len(bytes)))
    if _,err=writer.Write(hdr[:]);err!=nil{return err}
    _,err=writer.Write(bytes)
    return err
}
func defaultConfigPath() (string,error) {
    local:=os.Getenv("LOCALAPPDATA")
    if local=="" {return "",fmt.Errorf("LOCALAPPDATA not defined")}
    return filepath.Join(local,"MeshScout","config","pair.json"),nil
}
func main() {
    p,err:=defaultConfigPath();if err!=nil {fmt.Fprintln(os.Stderr,err);return}
    if err=handle(os.Stdin,os.Stdout,os.Args[1:],p);err!=nil {fmt.Fprintln(os.Stderr,"MeshScout NativeHost: ",err)}
}
