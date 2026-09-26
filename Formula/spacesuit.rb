require "json"

class Spacesuit < Formula
  desc "Isolated development environments for coding agents"
  homepage "https://github.com/littleware/spacesuit"
  url "https://github.com/littleware/spacesuit.git",
      tag:      "homebrew-test-c8df2f0641a1",
      revision: "c8df2f0641a15aee8a515c16e627636a268765ae"
  version "0.1.0-pre.c8df2f0641a1"
  license "Apache-2.0"

  bottle do
    root_url "https://ghcr.io/v2/littleware/spacesuit"
    sha256 cellar: :any_skip_relocation, arm64_sequoia: "18872f7066d4abe30c70ceec4b248e786baa9678bfee8381ed1735ac93d7a346"
    sha256 cellar: :any_skip_relocation, sequoia:       "58a130f67b1f041be635835582c157eec49124fca7ab80ed5af07d8ffd2f1ffa"
  end

  depends_on "cargo-about" => :build
  depends_on "rust" => :build
  depends_on :macos

  def install
    ENV["SPACESUIT_SOURCE_REVISION"] = stable.specs[:revision]
    ENV["SPACESUIT_BUILD_ID"] = "homebrew-#{version}"
    system "cargo", "install", "--bin", "spacesuit", *std_cargo_args(path: "crates/spacesuit-cli")

    generate_completions_from_executable(bin/"spacesuit", "completion", shells: [:bash, :zsh])
    system "cargo", "about", "generate", "--manifest-path", "Cargo.toml", "--workspace",
           "--all-features", "--locked", "--fail", "--config", "release/about.toml",
           "--output-file", "THIRD_PARTY_NOTICES.txt", "release/third-party-notices.hbs"
    pkgshare.install "LICENSE", "THIRD_PARTY_NOTICES.txt"
    cp Formula["rust"].opt_share/"doc/rustc/COPYRIGHT-library.html", pkgshare/"RUST_LIBRARY_LICENSES.html"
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
