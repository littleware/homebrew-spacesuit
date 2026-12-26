require "json"
require "digest"

class Spacesuit < Formula
  desc "Isolated development environments for coding agents"
  homepage "https://github.com/spacesuitdev/spacesuit"
  url "https://github.com/spacesuitdev/spacesuit.git",
      revision: "0d48d1cd6dbd86a72318a3d077642610f0171251"
  version "0.1.0"
  license "Apache-2.0"

  bottle do
    root_url "https://ghcr.io/v2/spacesuitdev/spacesuit"
    manifest_sha256 "f7da358174a1a3a90ec8ff115d30aae6b5be2349976e22fa884c48cc9a759461"
    sha256 cellar: :any_skip_relocation, arm64_sequoia: "6d5476cd66bfa28526dbd77f2cc60a72e875f2ea31dfb5d61406e175323181ff"
    sha256 cellar: :any_skip_relocation, sequoia:       "317d20531853b872f6cb89c93299b53a4a864d96412e8300b45a40316f69f94c"
  end

  depends_on "cargo-about" => :build
  depends_on "python@3.13" => :build
  depends_on "rust" => :build
  depends_on :macos

  resource "collaboration-payload" do
    url "https://github.com/spacesuitdev/spacesuit/releases/download/v0.1.0/collaboration.bundle.json"
    sha256 "e38a45cfb13a967d908461148c5c6421a51d0711f79ac080699339ade44eae43"
  end

  # Homebrew's generated library notice can omit the external crate attributions.
  # Extract only the notice from the matching upstream compiler distribution.
  resource "rust-library-notices" do
    on_arm do
      url "https://static.rust-lang.org/dist/2026-08-20/rustc-1.98.0-aarch64-apple-darwin.tar.xz"
      sha256 "287edbc2e285b9c23ef7b085413b90cb8539909eda9c4b49f2a55ec0b52819d4"
    end
    on_intel do
      url "https://static.rust-lang.org/dist/2026-08-20/rustc-1.98.0-x86_64-apple-darwin.tar.xz"
      sha256 "c82d8f536955a9d6fc4465637fce5dcacf1d3913a98b5eb7edd9ead5a8b3f509"
    end
  end

  def fetch
    system "cargo", "fetch", *std_cargo_fetch_args
    system "cargo", "about", "generate", "--manifest-path", "Cargo.toml", "--workspace",
           "--all-features", "--locked", "--fail", "--config", "release/about.toml",
           "--output-file", "THIRD_PARTY_NOTICES.txt", "release/third-party-notices.hbs"
  end

  def install
    rust_commit = Utils.safe_popen_read("rustc", "--version", "--verbose")[/^commit-hash: (\h+)$/, 1]
    odie "Refresh Rust library notices for this compiler" if rust_commit != "88d9e12ae178fab0fb5cc050a94da85685d449ea"

    ENV["SPACESUIT_SOURCE_REVISION"] = stable.specs[:revision]
    ENV["SPACESUIT_BUILD_ID"] = "homebrew-#{version}"
    system "cargo", "install", "--bins", *std_cargo_args(path: "crates/spacesuit-cli")
    libexec.install bin/"spacesuit-setup"
    generate_completions_from_executable(bin/"spacesuit", "completion", shells: [:bash, :zsh])

    resource("collaboration-payload").stage do
      ENV["SPACESUIT_COLLABORATION_BINDING"] = "04a04cc15e07f2c3b8f875740e6750d8f72dbe3862cae05a4a286d2cc7300b5a"
      system formula_opt_bin("python@3.13")/"python3.13",
             buildpath/"packaging/collaboration/build_bundle.py",
             "--source-bundle", Pathname.pwd/"collaboration.bundle.json",
             "--output", buildpath/"verified-collaboration.bundle.json"
    end
    share.install buildpath/"verified-collaboration.bundle.json" => "collaboration.bundle.json"
    pkgshare.install "LICENSE", "THIRD_PARTY_NOTICES.txt"
    cp Formula["rust"].opt_share/"doc/rustc/COPYRIGHT-library.html", pkgshare/"HOMEBREW_RUST_LIBRARY_LICENSES.html"
    resource("rust-library-notices").stage do
      pkgshare.install "rustc/share/doc/rust/COPYRIGHT-library.html" => "RUST_LIBRARY_LICENSES.html"
    end
  end

  post_install_steps do
    run "spacesuit-setup", args: ["homebrew"], base: :libexec
  end

  def caveats
    "Install Docker Desktop or OrbStack to run Spacesuit environments."
  end

  test do
    identity = JSON.parse(shell_output("#{bin}/spacesuit --version --format json")).fetch("product")
    assert_equal "0.1.0", identity.fetch("productVersion")
    assert_equal stable.specs[:revision], identity.fetch("sourceRevision")
    assert_equal "macos", identity.fetch("targetOs")
    assert_equal Hardware::CPU.arm? ? "arm64" : "amd64", identity.fetch("targetArchitecture")
    system libexec/"spacesuit-setup", "homebrew", "--verify"
    assert_equal "e38a45cfb13a967d908461148c5c6421a51d0711f79ac080699339ade44eae43", Digest::SHA256.file(share/"collaboration.bundle.json").hexdigest

    system bin/"spacesuit", "init", "--local-only"
    result = JSON.parse(shell_output("#{bin}/spacesuit config validate --format json"))
    assert_equal "valid", result.fetch("status")
    (testpath/"invalid.yaml").write "unexpected: true\n"
    shell_output("#{bin}/spacesuit config validate invalid.yaml 2>&1", 2)
    assert_path_exists bash_completion/"spacesuit"
    assert_path_exists zsh_completion/"_spacesuit"
    %w[LICENSE THIRD_PARTY_NOTICES.txt HOMEBREW_RUST_LIBRARY_LICENSES.html].each do |notice|
      assert_predicate pkgshare/notice, :size?
    end
    assert_equal "68129500b616d5838629e68f55ff3aed5e096dacf60ce9eb41bbe599a563afa6",
                 Digest::SHA256.file(pkgshare/"RUST_LIBRARY_LICENSES.html").hexdigest
  end
end
