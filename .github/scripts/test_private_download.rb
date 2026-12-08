# frozen_string_literal: true

require "download_strategy"
require_relative "../../lib/github_release"

# Exercise the repository/asset boundary with Homebrew's actual strategy class.
# Only the GitHub response and final network transfer are replaced here.
# These deliberate test doubles run in this separate Ruby process only.
# rubocop:disable Lint/DuplicateMethods, Style/OneClassPerFile
class CurlDownloadStrategy
  def fetch(timeout: nil)
    [url, meta.fetch(:headers)]
  end
end

module GitHub
  class << self
    attr_accessor :release_fixture

    def get_release(_owner, _repository, _tag)
      release_fixture
    end
  end

  module API
    class << self
      attr_accessor :test_credential

      def credentials
        test_credential
      end
    end
  end
end

# rubocop:enable Lint/DuplicateMethods, Style/OneClassPerFile

url = "https://github.com/owner/spacesuit/releases/download/test-build/spacesuit.bottle.tar.gz"
api_url = "https://api.github.com/repos/owner/spacesuit/releases/assets/42"
fixture = { "tag_name" => "test-build", "draft" => false,
            "assets" => [{ "name" => "spacesuit.bottle.tar.gz", "id" => 42, "state" => "uploaded",
                           "url" => api_url, "browser_download_url" => url }] }
GitHub.release_fixture = fixture
GitHub::API.test_credential = "test-token"
fetch = lambda { |target = url|
  SpacesuitPrivateReleaseDownloadStrategy.new(target, "spacesuit", Version.new("0.1.0")).fetch
}
result = fetch.call
raise "Asset API/authentication binding differs" if result != [api_url,
                                                               ["Accept: application/octet-stream",
                                                                "Authorization: Bearer test-token"]]

reject = lambda do |target = url|
  begin
    fetch.call(target)
  rescue CurlDownloadStrategyError
    next
  end
  raise "Unexpectedly accepted invalid release input"
end
reject.call(url.sub("github.com", "example.com"))
reject.call(url.sub("https:", "http:"))
reject.call(url.sub("spacesuit.bottle.tar.gz", "missing.bottle.tar.gz"))
GitHub::API.test_credential = ""
reject.call
GitHub::API.test_credential = "test-token"
GitHub.release_fixture = fixture.merge("draft" => true)
reject.call
GitHub.release_fixture = fixture.merge("assets" => fixture["assets"] * 2)
reject.call
GitHub.release_fixture = fixture.merge("assets" => [fixture["assets"].first.merge("url" => "https://example.com/42")])
reject.call
puts "Private release download boundaries: 8 checks passed"
