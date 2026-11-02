require "json"
require "digest"
require "#{Tap.fetch("littleware/spacesuit").path}/lib/github_release"

class Spacesuit < Formula
  desc "Isolated development environments for coding agents"
  homepage "https://github.com/littleware/spacesuit"
  url "https://github.com/littleware/spacesuit.git",
      revision: "c34729a2a7e94ff8f1425c368cb8764a3e46afbe"
  version "0.1.0-pre.c34729a2a7e9"
  license "Apache-2.0"

  bottle do
    root_url "https://github.com/littleware/spacesuit/releases/download/homebrew-bottles-c34729a2a7e9",
             using: SpacesuitPrivateReleaseDownloadStrategy
    sha256 cellar: :any_skip_relocation, golden_gate: "b24a937417302527632cadfd128d7416e0f09ae1584d0401b8be7bc842ee943e"
  end

  env :std

  depends_on "cargo-about" => :build
  depends_on "python@3.13" => :build
  depends_on "rust" => :build
  depends_on :macos

  resource "collaboration-payload" do
    url "https://api.github.com/repos/littleware/spacesuit/releases/assets/0",
        headers: ["Accept: application/octet-stream",
                  "Authorization: Bearer #{ENV.fetch("HOMEBREW_GITHUB_API_TOKEN", "")}"]
    sha256 "0ac52469e47b46d6f89aec9821680bd838edec3237ff02265e088afbae77eec3"
  end

  def fetch
    system "cargo", "fetch", *std_cargo_fetch_args
    system "cargo", "about", "generate", "--manifest-path", "Cargo.toml", "--workspace",
           "--all-features", "--locked", "--fail", "--config", "release/about.toml",
           "--output-file", "THIRD_PARTY_NOTICES.txt", "release/third-party-notices.hbs"
  end

  def install
    ENV["SPACESUIT_SOURCE_REVISION"] = stable.specs[:revision]
    ENV["SPACESUIT_BUILD_ID"] = "homebrew-#{version}"
    system "cargo", "install", "--bins", *std_cargo_args(path: "crates/spacesuit-cli")
    libexec.install bin/"spacesuit-setup"
    generate_completions_from_executable(bin/"spacesuit", "completion", shells: [:bash, :zsh])

    resource("collaboration-payload").stage do
      system formula_opt_bin("python@3.13")/"python3.13",
             buildpath/"packaging/collaboration/build_bundle.py",
             "--source-bundle", Pathname.pwd/"collaboration.bundle.json",
             "--output", buildpath/"verified-collaboration.bundle.json"
    end
    share.install buildpath/"verified-collaboration.bundle.json" => "collaboration.bundle.json"
    pkgshare.install "LICENSE", "THIRD_PARTY_NOTICES.txt"
    cp Formula["rust"].opt_share/"doc/rustc/COPYRIGHT-library.html", pkgshare/"RUST_LIBRARY_LICENSES.html"
  end

  post_install_steps do
    run "spacesuit-setup", args: ["homebrew"], base: :libexec
  end

  def caveats
    "Unsigned private test build; signing and notarization are deferred. " \
      "Install Docker Desktop or OrbStack to run Spacesuit environments."
  end

  test do
    identity = JSON.parse(shell_output("#{bin}/spacesuit --version --format json")).fetch("product")
    assert_equal "0.1.0", identity.fetch("productVersion")
    assert_equal stable.specs[:revision], identity.fetch("sourceRevision")
    assert_equal "macos", identity.fetch("targetOs")
    assert_equal Hardware::CPU.arm? ? "arm64" : "amd64", identity.fetch("targetArchitecture")
    system libexec/"spacesuit-setup", "homebrew", "--verify"
    assert_equal "0ac52469e47b46d6f89aec9821680bd838edec3237ff02265e088afbae77eec3", Digest::SHA256.file(share/"collaboration.bundle.json").hexdigest

    system bin/"spacesuit", "init", "--local-only"
    result = JSON.parse(shell_output("#{bin}/spacesuit config validate --format json"))
    assert_equal "valid", result.fetch("status")
    (testpath/"invalid.yaml").write "unexpected: true\n"
    shell_output("#{bin}/spacesuit config validate invalid.yaml 2>&1", 2)
    assert_path_exists bash_completion/"spacesuit"
    assert_path_exists zsh_completion/"_spacesuit"
    %w[LICENSE THIRD_PARTY_NOTICES.txt RUST_LIBRARY_LICENSES.html].each do |notice|
      assert_predicate pkgshare/notice, :size?
    end
  end
end
