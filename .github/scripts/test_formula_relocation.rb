# frozen_string_literal: true

require "fileutils"
require "formulary"
require "tmpdir"

# Exercise the installed copy outside the tap checkout.
source = Pathname(__dir__).parent.parent/"Formula/spacesuit.rb"
Dir.mktmpdir("spacesuit-formula-", HOMEBREW_CELLAR.to_s) do |directory|
  installed = Pathname(directory)/"0/.brew/spacesuit.rb"
  installed.dirname.mkpath
  FileUtils.cp(source, installed)
  # Newer Homebrew versions resolve formula names and local files separately.
  formula = Formulary.respond_to?(:from_path) ? Formulary.from_path(installed) : Formulary.factory(installed)
  raise "Installed formula identity differs" if formula.name != "spacesuit"
end

puts "Installed formula loads independently of the tap checkout"
