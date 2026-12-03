// Voorcontrole: evalueert elk leaf-cert met de macOS Security-framework
// (SecTrust, SSL-policy voor "localhost") met de test-CA als *custom anchor*.
// Dit benadert — maar is niet identiek aan — een CA die in de Keychain vertrouwd is.
// Gebruik: swift precheck.swift
import Foundation
import Security

let dir = URL(fileURLWithPath: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "certs")

func load(_ url: URL) -> SecCertificate? {
    guard let pem = try? String(contentsOf: url, encoding: .utf8) else { return nil }
    let b64 = pem.components(separatedBy: "\n").filter { !$0.hasPrefix("-----") }.joined()
    guard let der = Data(base64Encoded: b64) else { return nil }
    return SecCertificateCreateWithData(nil, der as CFData)
}

guard let ca = load(dir.appendingPathComponent("ca.pem")) else { fatalError("ca.pem niet gevonden") }
let files = (try FileManager.default.contentsOfDirectory(atPath: dir.path))
    .filter { $0.hasSuffix(".pem") && !$0.hasSuffix(".chain.pem") && $0 != "ca.pem" }.sorted()

for f in files {
    guard let leaf = load(dir.appendingPathComponent(f)) else { print("\(f): kan niet laden"); continue }
    var trust: SecTrust?
    SecTrustCreateWithCertificates([leaf, ca] as CFArray, SecPolicyCreateSSL(true, "localhost" as CFString), &trust)
    SecTrustSetAnchorCertificates(trust!, [ca] as CFArray)
    SecTrustSetAnchorCertificatesOnly(trust!, true)
    var err: CFError?
    let ok = SecTrustEvaluateWithError(trust!, &err)
    let name = f.replacingOccurrences(of: ".pem", with: "")
    let msg = ok ? "VERTROUWD" : "GEWEIGERD: \((err as Error?)?.localizedDescription ?? "?")"
    print(name.padding(toLength: 22, withPad: " ", startingAt: 0), msg)
}
