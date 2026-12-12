{
  description = "cbg-book - 《约束先于生成 / Constraints Before Generation》, a bilingual mdBook";

  inputs = {
    # mdBook >= 0.5 is required: book.toml here uses keys 0.4.x refuses to deserialize.
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    { self, nixpkgs }:
    let
      systems = [ "aarch64-darwin" "x86_64-darwin" "aarch64-linux" "x86_64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f (import nixpkgs { inherit system; }));
    in
    {
      formatter = forAllSystems (pkgs: pkgs.nixfmt-rfc-style);

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [ pkgs.mdbook pkgs.git pkgs.ripgrep pkgs.python3 ];

          shellHook = ''
            echo "dev shell - mdbook $(mdbook --version | sed 's/^mdbook v//') ($(uname -m) $(uname -s))"
            echo "  bash scripts/serve.sh    # build both languages, preview at http://localhost:8080"
            echo "  bash scripts/verify.sh   # the whole gate"
          '';
        };
      });
    };
}
