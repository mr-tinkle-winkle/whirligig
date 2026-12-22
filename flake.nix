{
  description = "Whirligig - spin a wheel with real pegs and a real, springy marker";

  inputs = {
    # Overridden by the parent flake's `inputs.nixpkgs.follows`.
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs }:
    let
      forAllSystems = nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ];

      mkWhirligig = pkgs:
        let
          python = pkgs.python3;
        in
        python.pkgs.buildPythonApplication {
          pname = "whirligig";
          version = "0.3.0";
          format = "pyproject";
          src = ./.;

          nativeBuildInputs = [ python.pkgs.setuptools pkgs.qt6.wrapQtAppsHook ];
          buildInputs = [
            pkgs.qt6.qtbase
            pkgs.qt6.qtwayland
            pkgs.qt6.qtsvg # the app icon
            pkgs.xcb-util-cursor
          ];
          propagatedBuildInputs = [ python.pkgs.pyside6 ];

          # The quick tests only: the rest click through a real window (run `pytest` in the dev shell).
          nativeCheckInputs = [ python.pkgs.pytest ];
          checkPhase = ''
            runHook preCheck
            QT_QPA_PLATFORM=offscreen WHIRLIGIG_SOUND=off HOME=$TMPDIR python -m pytest -q tests/test_core.py
            runHook postCheck
          '';
          pythonImportsCheck = [ "whirligig" "whirligig.gui.app" ];

          postInstall = ''
            install -Dm644 data/whirligig.desktop $out/share/applications/whirligig.desktop
            install -Dm644 data/whirligig.svg $out/share/icons/hicolor/scalable/apps/whirligig.svg
          '';

          # wrapQtApp explicitly: the hook doesn't reliably wrap Python entry-point scripts.
          dontWrapQtApps = true;
          postFixup = ''
            # pw-play (pipewire) makes the sound; paplay is the fallback
            wrapQtApp "$out/bin/whirligig" \
              --prefix PATH : ${pkgs.lib.makeBinPath [ pkgs.pipewire pkgs.pulseaudio ]}
          '';

          meta = {
            description = "Spin a wheel with real pegs and a real, springy marker";
            homepage = "https://github.com/mr-tinkle-winkle/whirligig";
            platforms = pkgs.lib.platforms.linux;
            mainProgram = "whirligig";
          };
        };
    in
    {
      packages = forAllSystems (system: {
        default = mkWhirligig (import nixpkgs { inherit system; });
      });

      apps = forAllSystems (system: {
        default = { type = "app"; program = "${self.packages.${system}.default}/bin/whirligig"; };
      });

      devShells = forAllSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.mkShell {
            packages = [
              (pkgs.python3.withPackages (ps: [ ps.pyside6 ps.pytest ]))
              pkgs.qt6.qtbase pkgs.qt6.qtwayland pkgs.pipewire
            ];
            shellHook = ''
              export QT_PLUGIN_PATH="${pkgs.qt6.qtbase}/lib/qt-6/plugins:${pkgs.qt6.qtwayland}/lib/qt-6/plugins''${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}"
            '';
          };
        });

      nixosModules.default = { config, lib, pkgs, ... }:
        let
          cfg = config.services.whirligig;
          pkg = self.packages.${pkgs.stdenv.hostPlatform.system}.default;
        in
        {
          options.services.whirligig = {
            enable = lib.mkEnableOption "Whirligig (spin the wheel)";
            user = lib.mkOption {
              type = lib.types.nullOr lib.types.str;
              default = null;
              description = "User to install Whirligig for. Null installs it for everyone.";
            };
          };

          # Nothing runs in the background, so this only installs the app.
          config = lib.mkIf cfg.enable {
            environment.systemPackages = lib.mkIf (cfg.user == null) [ pkg ];
            users.users = lib.mkIf (cfg.user != null) { ${cfg.user}.packages = [ pkg ]; };
          };
        };
    };
}
