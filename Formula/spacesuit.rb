require "json"
require "digest"
require "#{Tap.fetch("littleware/spacesuit").path}/lib/github_release"

class Spacesuit < Formula
  desc "Isolated development environments for coding agents"
  homepage "https://github.com/littleware/spacesuit"
  url "https://github.com/littleware/spacesuit.git",
      revision: "9ce506acb15dcfc6d339d87287df249ed79da48f37b39cbd2d50547c4cdbf225"
  version "0.1.0-pre.9ce506acb15d"
  license "Apache-2.0"

  bottle do
    root_url "https://github.com/littleware/homebrew-spacesuit/releases/download/homebrew-test-9ce506acb15d",
             using: SpacesuitPrivateReleaseDownloadStrategy
    rebuild 1
    sha256 cellar: :any_skip_relocation, arm64_golden_gate: "fbcf2ae9f3b444e2e37f78e9ab9b5611ce06d35a2fd4ce1f091014c5a11aecdd"
  end

  depends_on "cargo-about" => :build
  depends_on "python@3.13" => :build
  depends_on "rust" => :build
  depends_on :macos

  resource "collaboration-payload" do
    url "https://github.com/littleware/homebrew-spacesuit/releases/download/homebrew-test-9ce506acb15d/collaboration.bundle.json", using: SpacesuitPrivateReleaseDownloadStrategy
    sha256 "8559acc1f64f421be5d88a2d21392390bdefecc61f5d89fb49d6da1f65f14eb1"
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
    assert_equal "8559acc1f64f421be5d88a2d21392390bdefecc61f5d89fb49d6da1f65f14eb1", Digest::SHA256.file(share/"collaboration.bundle.json").hexdigest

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
