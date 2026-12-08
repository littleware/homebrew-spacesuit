# typed: strict
# frozen_string_literal: true

require "download_strategy"
require "utils/github"

# Resolve a private release's stable bottle URL to its authenticated asset API.
# Homebrew performs the download and verifies the formula's bottle checksum.
class SpacesuitPrivateReleaseDownloadStrategy < CurlDownloadStrategy
  def fetch(timeout: nil)
    release_url = @release_url ||= url
    match = %r{\Ahttps://github\.com/([\w.-]+)/([\w.-]+)/releases/download/([\w.+-]+)/([\w.+-]+)\z}.match(release_url)
    raise CurlDownloadStrategyError.new(release_url, "Expected an exact GitHub release asset URL") unless match

    owner, repository, tag, filename = match.captures
    token = GitHub::API.credentials
    if token.to_s.empty?
      raise CurlDownloadStrategyError.new(release_url,
                                          "Set HOMEBREW_GITHUB_API_TOKEN with repository read access")
    end

    release = GitHub.get_release(owner, repository, tag)
    if release["tag_name"] != tag || release["draft"] != false
      raise CurlDownloadStrategyError.new(release_url, "Expected the published release at the requested tag")
    end

    assets = release.fetch("assets").select { |asset| asset["name"] == filename }
    if assets.length != 1
      raise CurlDownloadStrategyError.new(release_url, "Expected exactly one matching release asset")
    end

    asset = assets.first
    asset_id = asset["id"]
    asset_url = "https://api.github.com/repos/#{owner}/#{repository}/releases/assets/#{asset_id}"
    valid_asset = asset_id.is_a?(Integer) && asset_id.positive? && asset["state"] == "uploaded" &&
                  asset["url"] == asset_url && asset["browser_download_url"] == release_url
    unless valid_asset
      raise CurlDownloadStrategyError.new(release_url, "Release asset identity differs from the requested repository")
    end

    @url = asset_url
    meta[:headers] = ["Accept: application/octet-stream", "Authorization: Bearer #{token}"]
    super
  end
end
