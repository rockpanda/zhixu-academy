<%@ WebHandler Language="C#" Class="AcademyLogin" %>
<%@ Assembly Name="System.Web.Extensions, Version=4.0.0.0, Culture=neutral, PublicKeyToken=31BF3856AD364E35" %>
using System;
using System.Collections.Generic;
using System.Configuration;
using System.IO;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Web;
using System.Web.Script.Serialization;

public sealed class AcademyLogin : IHttpHandler {
    public bool IsReusable { get { return false; } }

    public void ProcessRequest(HttpContext context) {
        var request = context.Request;
        var response = context.Response;
        response.Cache.SetNoStore();
        response.Headers["Referrer-Policy"] = "no-referrer";
        response.Headers["X-Frame-Options"] = "DENY";
        response.TrySkipIisCustomErrors = true;
        response.ContentType = "text/plain; charset=utf-8";
        var identity = request.LogonUserIdentity;
        var state = request.QueryString["state"] ?? "";
        if (!request.IsSecureConnection || request.HttpMethod != "GET" ||
            !Regex.IsMatch(state, @"\A[A-Za-z0-9_-]{43}\z") ||
            !request.IsAuthenticated || identity == null || !identity.IsAuthenticated ||
            identity.User == null || !identity.Name.StartsWith(Environment.MachineName + @"\", StringComparison.OrdinalIgnoreCase)) {
            response.StatusCode = 403;
            response.Write("Please start from the academy and use a local Windows account.");
            return;
        }
        string origin = ConfigurationManager.AppSettings["AcademyOrigin"] ?? "";
        if (!Regex.IsMatch(origin, @"\Ahttps://[A-Za-z0-9.-]+(:[0-9]{1,5})?\z")) {
            response.StatusCode = 503;
            return;
        }
        try {
            var key = File.ReadAllText(ConfigurationManager.AppSettings["AcademyKeyFile"], Encoding.ASCII).Trim();
            if (!Regex.IsMatch(key, @"\A[A-Za-z0-9_-]{43,128}\z")) throw new InvalidDataException();
            var json = new JavaScriptSerializer { MaxJsonLength = 2048 };
            var payload = Encoding.UTF8.GetBytes(json.Serialize(new { state = state, sid = identity.User.Value }));
            var post = (HttpWebRequest)WebRequest.Create(origin + "/auth/windows/attest");
            post.Method = "POST";
            post.Timeout = post.ReadWriteTimeout = 8000;
            post.AllowAutoRedirect = false;
            post.Proxy = null;
            post.ContentType = "application/json";
            post.ContentLength = payload.Length;
            post.Headers[HttpRequestHeader.Authorization] = "Bearer " + key;
            using (var stream = post.GetRequestStream()) stream.Write(payload, 0, payload.Length);
            string code;
            using (var result = (HttpWebResponse)post.GetResponse())
            using (var reader = new StreamReader(result.GetResponseStream())) {
                if (result.StatusCode != HttpStatusCode.OK) throw new InvalidDataException();
                code = json.Deserialize<Dictionary<string, string>>(reader.ReadToEnd())["code"];
            }
            if (!Regex.IsMatch(code, @"\A[A-Za-z0-9_-]{43}\z")) throw new InvalidDataException();
            response.Redirect(origin + "/auth/windows/callback?code=" + code, false);
        } catch (Exception) {
            response.Redirect(origin + "/auth/windows/callback", false);
        }
    }
}
