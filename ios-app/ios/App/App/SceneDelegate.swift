import UIKit
import Capacitor

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }

        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = MenareBridgeViewController()
        window?.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}

/// Capacitor screen with Menare's own small native helper registered.
class MenareBridgeViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(MenareLangPlugin())
    }
}

/// The app's language (Kurdish, Arabic or English) is chosen inside the app.
/// This tells iOS the same choice, so iOS texts such as the location permission
/// (en/ar/ckb.lproj/InfoPlist.strings) are shown in the app's language too.
/// Design & Development Hemn A.Muhammad
@objc(MenareLangPlugin)
public class MenareLangPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "MenareLangPlugin"
    public let jsName = "MenareLang"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "get", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "set", returnType: CAPPluginReturnPromise)
    ]
    private let supported = ["ckb", "ar", "en"]

    /// The language iOS uses for this app's own texts right now.
    @objc func get(_ call: CAPPluginCall) {
        call.resolve(["lang": Bundle.main.preferredLocalizations.first ?? "en"])
    }

    /// Puts the chosen language first in this app's language list.
    @objc func set(_ call: CAPPluginCall) {
        guard let lang = call.getString("lang"), supported.contains(lang) else {
            call.reject("Unsupported language")
            return
        }
        var list = UserDefaults.standard.stringArray(forKey: "AppleLanguages") ?? Locale.preferredLanguages
        list.removeAll { $0 == lang || $0.hasPrefix(lang + "-") }
        list.insert(lang, at: 0)
        UserDefaults.standard.set(list, forKey: "AppleLanguages")
        call.resolve(["lang": lang])
    }
}
