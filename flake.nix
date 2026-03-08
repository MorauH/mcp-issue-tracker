{
  description = "Issue Tracker MCP Server";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs?ref=nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs {
          system = system;
          config.allowUnfree = true;
        };

        pythonEnv = pkgs.python313.withPackages (ps: with ps; [
          mcp
          pydantic
        ]);
      in
      {
        devShells.default = pkgs.mkShell {

          buildInputs = with pkgs; [
            pythonEnv
          ];

          shellHook = ''
            export PYTHONPATH="${pythonEnv}/${pythonEnv.sitePackages}:$PYTHONPATH"
            export PYTHONPATH=$PYTHONPATH:$(pwd)
          '';
        };

        packages.default = pkgs.python313Packages.buildPythonPackage {
          pname = "mcp-issue-tracker";
          version = "0.1.0";
          src = ./.;

          pyproject = true;
          build-system = [ pkgs.python313Packages.setuptools ];

          propagatedBuildInputs = with pkgs.python313Packages; [
            mcp
            pydantic
          ];
        };

        apps.default = {
          type = "app";
          program = "${self.packages.${system}.default}/bin/mcp-issue-tracker";
        };
      });
}
