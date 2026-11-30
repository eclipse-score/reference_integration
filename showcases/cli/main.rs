// *******************************************************************************
// Copyright (c) 2026 Contributors to the Eclipse Foundation
//
// See the NOTICE file(s) distributed with this work for additional
// information regarding copyright ownership.
//
// This program and the accompanying materials are made available under the
// terms of the Apache License Version 2.0 which is available at
// <https://www.apache.org/licenses/LICENSE-2.0>
//
// SPDX-License-Identifier: Apache-2.0
// *******************************************************************************
use anyhow::{Context, Result};
use clap::Parser;
use serde::Deserialize;
use std::{collections::HashMap, env, fs, path::Path};

use cliclack::{clear_screen, confirm, intro, multiselect, outro};
use std::io::{BufRead, BufReader};
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};

#[derive(Parser)]
#[command(name = "SCORE CLI")]
#[command(about = "SCORE CLI showcase entrypoint", long_about = None)]
struct Args {
    /// Examples to run (comma-separated names, or "all" to run all examples, skips interactive selection)
    #[arg(long)]
    examples: Option<String>,
}

#[derive(Debug, Deserialize, Clone)]
struct AppConfig {
    path: String,
    dir: Option<String>,
    args: Vec<String>,
    env: HashMap<String, String>,
    delay: Option<u64>, // delay in seconds before running the next app
    wait_for: Option<WaitFor>,
}

/// Blocks the start of an app until an earlier app printed a line containing `pattern`.
#[derive(Debug, Deserialize, Clone)]
struct WaitFor {
    app: usize, // 1-based index of an earlier app
    pattern: String,
    timeout: Option<u64>, // seconds, defaults to DEFAULT_WAIT_TIMEOUT_SECS
}

const DEFAULT_WAIT_TIMEOUT_SECS: u64 = 30;

/// Output lines of one app, shared with the thread that forwards them to our stdout.
type OutputLog = Arc<(Mutex<Vec<String>>, Condvar)>;

fn forward_output(child: &mut Child) -> Option<OutputLog> {
    let log: OutputLog = Arc::new((Mutex::new(Vec::new()), Condvar::new()));
    let mut piped = false;
    // The log destination stream is not known up front, so scan both and keep each on its own stream.
    if let Some(stdout) = child.stdout.take() {
        piped = true;
        spawn_forwarder(stdout, false, Arc::clone(&log));
    }
    if let Some(stderr) = child.stderr.take() {
        piped = true;
        spawn_forwarder(stderr, true, Arc::clone(&log));
    }
    piped.then_some(log)
}

fn spawn_forwarder<R: std::io::Read + Send + 'static>(stream: R, is_stderr: bool, log: OutputLog) {
    std::thread::spawn(move || {
        for line in BufReader::new(stream).lines().map_while(Result::ok) {
            if is_stderr {
                eprintln!("{}", line);
            } else {
                println!("{}", line);
            }
            let (lines, cond) = &*log;
            lines.lock().unwrap().push(line);
            cond.notify_all();
        }
    });
}

fn wait_for_output(log: &OutputLog, pattern: &str, timeout: Duration) -> bool {
    let (lines, cond) = &**log;
    let deadline = Instant::now() + timeout;
    let mut guard = lines.lock().unwrap();
    loop {
        if guard.iter().any(|l| l.contains(pattern)) {
            return true;
        }
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            return false;
        }
        guard = cond.wait_timeout(guard, remaining).unwrap().0;
    }
}

#[derive(Debug, Deserialize, Clone)]
struct ScoreConfig {
    name: String,
    description: String,
    apps: Vec<AppConfig>,
}

fn print_banner() {
    let color_code = "\x1b[38;5;99m";
    let reset_code = "\x1b[0m";

    let banner = r#"
   ███████╗       ██████╗ ██████╗ ██████╗ ███████╗
   ██╔════╝      ██╔════╝██╔═══██╗██╔══██╗██╔════╝
   ███████╗█████╗██║     ██║   ██║██████╔╝█████╗  
   ╚════██║╚════╝██║     ██║   ██║██╔══██╗██╔══╝  
   ███████║      ╚██████╗╚██████╔╝██║  ██║███████╗
   ╚══════╝       ╚═════╝ ╚═════╝ ╚═╝  ╚═╝╚══════╝
"#;

    println!("{}{}{}", color_code, banner, reset_code);
}

fn pause_for_enter() -> Result<()> {
    let result = confirm("Do you want to select examples to run?")
        .initial_value(true)
        .interact()?;
    if !result {
        outro("Falling back to the console. Goodbye!")?;
        std::process::exit(0);
    }
    Ok(())
}

fn main() -> Result<()> {
    let args = Args::parse();

    let root_dir = env::var("SCORE_CLI_INIT_DIR").unwrap_or_else(|_| "/showcases".to_string());

    let mut configs = Vec::new();
    visit_dir(Path::new(&root_dir), &mut configs)?;

    if configs.is_empty() {
        anyhow::bail!("No *.score.json files found under {}", root_dir);
    }

    let selected = if let Some(examples_str) = args.examples {
        // Non-interactive mode: use provided examples
        let mut selected_indices = Vec::new();

        if examples_str.to_lowercase() == "all" {
            // Select all available examples
            selected_indices = (0..configs.len()).collect();
            println!("Running all {} examples", configs.len());
        } else {
            // Match specific examples
            let requested_examples: Vec<&str> = examples_str.split(',').map(|s| s.trim()).collect();

            for (i, config) in configs.iter().enumerate() {
                if requested_examples.contains(&config.name.as_str()) {
                    selected_indices.push(i);
                }
            }

            if selected_indices.is_empty() {
                anyhow::bail!(
                    "No examples found matching: {}. Available examples: {}",
                    examples_str,
                    configs.iter().map(|c| c.name.as_str()).collect::<Vec<_>>().join(", ")
                );
            }

            println!("Running examples: {}", examples_str);
        }

        selected_indices
    } else {
        // Interactive mode
        print_banner();
        intro("WELCOME TO SHOWCASE ENTRYPOINT")?;
        pause_for_enter()?;

        clear_screen()?;

        // Create options for multiselect
        let options: Vec<(usize, String, String)> = configs
            .iter()
            .enumerate()
            .map(|(i, c)| (i, c.name.clone(), c.description.clone()))
            .collect();

        let selected: Vec<usize> =
            multiselect("Select examples to run (use space to select (multiselect supported), enter to run examples):")
                .items(&options)
                .interact()?;

        if selected.is_empty() {
            outro("No examples selected. Goodbye!")?;
            return Ok(());
        }

        selected
    };

    let mut failed = Vec::new();
    for index in selected {
        if let Err(err) = run_score(&configs[index], &root_dir) {
            println!("❌ Example '{}' failed: {:#}", configs[index].name, err);
            failed.push(configs[index].name.as_str());
        }
    }

    if !failed.is_empty() {
        anyhow::bail!("{} example(s) failed: {}", failed.len(), failed.join(", "));
    }

    outro("All done!")?;

    Ok(())
}

fn visit_dir(dir: &Path, configs: &mut Vec<ScoreConfig>) -> Result<()> {
    for entry in fs::read_dir(dir).with_context(|| format!("Failed to read directory {:?}", dir))? {
        let entry = entry?;
        let path = entry.path();

        if path.is_symlink() {
            continue;
        }

        if path.is_dir() {
            visit_dir(&path, configs)?;
            continue;
        }

        if is_score_file(&path) {
            let content = fs::read_to_string(&path).with_context(|| format!("Failed reading {:?}", path))?;
            let value: serde_json::Value =
                serde_json::from_str(&content).with_context(|| format!("Invalid JSON in {:?}", path))?;
            if value.is_array() {
                let found: Vec<ScoreConfig> =
                    serde_json::from_value(value).with_context(|| format!("Invalid JSON array in {:?}", path))?;
                configs.extend(found);
            } else {
                let config: ScoreConfig =
                    serde_json::from_value(value).with_context(|| format!("Invalid JSON in {:?}", path))?;
                configs.push(config);
            }
        }
    }
    Ok(())
}

fn is_score_file(path: &Path) -> bool {
    path.file_name()
        .and_then(|n| n.to_str())
        .map(|n| n.ends_with(".score.json"))
        .unwrap_or(false)
}

fn resolve_path(path: &str, root_dir: &str) -> String {
    const CANONICAL_ROOT: &str = "/showcases";
    if let Some(suffix) = path.strip_prefix(CANONICAL_ROOT) {
        format!("{}{}", root_dir, suffix)
    } else {
        path.to_string()
    }
}

fn run_score(config: &ScoreConfig, root_dir: &str) -> Result<()> {
    println!("▶ Running example: {}", config.name);

    let mut children: Vec<(usize, String, Child)> = Vec::new();
    let mut outputs: HashMap<usize, OutputLog> = HashMap::new();
    // Only apps that others wait on get piped output; the rest keep the inherited streams.
    let watched: Vec<usize> = config
        .apps
        .iter()
        .filter_map(|a| a.wait_for.as_ref().map(|w| w.app))
        .collect();

    let now = std::time::Instant::now();
    println!("{:?} Starting example '{}'", now.elapsed(), config.name);
    for (i, app) in config.apps.iter().enumerate() {
        let app = app.clone(); // Clone for ownership

        if let Some(wait) = &app.wait_for {
            let timeout = Duration::from_secs(wait.timeout.unwrap_or(DEFAULT_WAIT_TIMEOUT_SECS));
            // The pattern is deliberately not echoed: callers that scan the CLI output for the same text
            // (e.g. the platform integration tests) would match this line instead of the real one.
            println!(
                "{:?}  App {}: waiting for output of app {}...",
                now.elapsed(),
                i + 1,
                wait.app
            );
            let found = outputs
                .get(&wait.app)
                .map(|log| wait_for_output(log, &wait.pattern, timeout))
                .unwrap_or(false);
            if !found {
                // Stop everything, otherwise long-running apps would keep the CLI hanging.
                for (_, _, child) in children.iter_mut() {
                    let _ = child.kill();
                    let _ = child.wait();
                }
                anyhow::bail!(
                    "app {} did not print \"{}\" within {:?} (or app {} is not an earlier app)",
                    wait.app,
                    wait.pattern,
                    timeout,
                    wait.app
                );
            }
        }

        if let Some(delay_secs) = app.delay {
            if delay_secs > 0 {
                println!(
                    "{:?}  App {}: waiting {} seconds before start...",
                    now.elapsed(),
                    i + 1,
                    delay_secs
                );
                std::thread::sleep(Duration::from_secs(delay_secs));
            }
        }

        let resolved_path = resolve_path(&app.path, root_dir);
        let resolved_dir = app.dir.as_deref().map(|d| resolve_path(d, root_dir));

        println!("{:?} App {}: starting {}", now.elapsed(), i + 1, resolved_path);

        let mut cmd = Command::new(&resolved_path);
        cmd.args(&app.args);
        cmd.envs(&app.env);
        if watched.contains(&(i + 1)) {
            cmd.stdout(Stdio::piped());
            cmd.stderr(Stdio::piped());
        }
        if let Some(ref dir) = resolved_dir {
            cmd.current_dir(dir);
        }

        let mut child = cmd
            .spawn()
            .with_context(|| format!("Failed to start app {}: {}", i + 1, resolved_path))?;
        if let Some(log) = forward_output(&mut child) {
            outputs.insert(i + 1, log);
        }

        println!("App {}: spawned command {:?}", i + 1, cmd);

        children.push((i + 1, resolved_path, child));
    }

    // Join every app before reporting, so a failing app does not leave the others running.
    let mut failed = Vec::new();
    for (i, path, mut child) in children {
        let status = child
            .wait()
            .with_context(|| format!("Failed to wait for app {}: {}", i, path))?;

        println!("App {}: finished {} ({})", i, path, status);

        if !status.success() {
            failed.push(format!("app {} `{}` ({})", i, path, status));
        }
    }

    if !failed.is_empty() {
        anyhow::bail!("{}", failed.join(", "));
    }

    println!("✅ Example '{}' finished successfully.", config.name);
    Ok(())
}
