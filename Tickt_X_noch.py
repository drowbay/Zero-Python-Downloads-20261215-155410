"""Tickt X noch? Eine X-Feld-Uhr mit Python 3 und ohne Zusatzpakete."""

from math import exp, pi, sqrt


V0 = 0.40
LAMBDA = 10_000.0
MATTER_DENSITY = 0.03
MAX_EXPANSION = 1.8  # ln(a), bei a(0) = 1
MAX_TICKS = 8
CASES = (
    ("Referenz", -100.0, 0.010),
    ("Nur lokal", -70.0, 0.010),
    ("Nur W", -120.0, 0.010),
    ("Lokal + W", -90.0, 0.010),
    ("Stark gedämpft", 0.01, 0.0001),
)


def densities(state, r):
    x, velocity, expansion = state
    potential = V0 + 0.5 * r * x**2 + 0.25 * LAMBDA * x**4
    rho_x = 0.5 * velocity**2 + potential
    return rho_x, rho_x + MATTER_DENSITY * exp(-3.0 * expansion)


def derivatives(state, r, use_expansion):
    x, velocity, _ = state
    _, rho_total = densities(state, r)
    hubble = sqrt(rho_total)  # Normierung: 8πG/3 = 1, flacher Raum.
    acceleration = -3.0 * hubble * velocity - r * x - LAMBDA * x**3
    if use_expansion:
        # Kettenregel mit N = ln(a) und dN/dt = H.
        return velocity / hubble, acceleration / hubble, 1.0
    return velocity, acceleration, hubble


def shifted(state, slope, step):
    return tuple(value + step * change for value, change in zip(state, slope))


def rk4(state, step, r, use_expansion):
    first = derivatives(state, r, use_expansion)
    second = derivatives(shifted(state, first, step / 2), r, use_expansion)
    third = derivatives(shifted(state, second, step / 2), r, use_expansion)
    fourth = derivatives(shifted(state, third, step), r, use_expansion)
    return tuple(
        value + step * (a + 2 * b + 2 * c + d) / 6
        for value, a, b, c, d in zip(state, first, second, third, fourth)
    )


def simulate(r, displacement, use_expansion=False):
    equilibrium = sqrt(max(0.0, -r / LAMBDA))
    state = (equilibrium + displacement, 0.0, 0.0)
    step = 0.0008 if use_expansion else 0.002
    passages = []

    while state[2] < MAX_EXPANSION and len(passages) <= MAX_TICKS:
        next_state = rk4(state, step, r, use_expansion)
        if state[0] > equilibrium >= next_state[0]:
            fraction = (state[0] - equilibrium) / (state[0] - next_state[0])
            crossing = tuple(
                before + fraction * (after - before)
                for before, after in zip(state, next_state)
            )
            if crossing[2] <= MAX_EXPANSION:
                passages.append(crossing)
        state = next_state
    return passages


def main():
    print("TICKT X NOCH? — Zwei Rechenwege, eine X-Feld-Uhr")
    print("Tick 0 ist der erste abwärts gerichtete Durchgang durch die Ruhelage.")
    print("Omega_X enthält die Ruheenergie und die Schwingungsenergie des Feldes.")
    for name, r, displacement in CASES:
        time_run = simulate(r, displacement)
        expansion_run = simulate(r, displacement, use_expansion=True)
        frequency = sqrt(-2 * r if r < 0 else r)
        print(f"\n{name} | r = {r:g} | omega_X = {frequency:.3f}")
        if time_run:
            print("Tick |       a(t) |       a(N) | Omega_X(t) | Omega_X(N) | Delta N")
        max_difference = 0.0
        for tick, (by_time, by_expansion) in enumerate(zip(time_run, expansion_run)):
            a_time, a_expansion = exp(by_time[2]), exp(by_expansion[2])
            rho_x, total = densities(by_time, r)
            other_rho_x, other_total = densities(by_expansion, r)
            omega_time, omega_expansion = rho_x / total, other_rho_x / other_total
            max_difference = max(
                max_difference, abs(a_time - a_expansion), abs(omega_time - omega_expansion)
            )
            delta = f"{by_time[2] - time_run[tick - 1][2]:.5f}" if tick else "—"
            print(f"{tick:4d} | {a_time:10.6f} | {a_expansion:10.6f} | "
                  f"{omega_time:10.6f} | {omega_expansion:10.6f} | {delta}")
        if len(time_run) > 1:
            _, rho_at_start = densities(time_run[0], r)
            print(f"Erster Zyklus: 2*pi*H/omega_X am Start ≈ {2*pi*sqrt(rho_at_start)/frequency:.5f}")
        elif len(time_run) == len(expansion_run):
            print(f"Kein vollständiger Tick bis a = {exp(MAX_EXPANSION):.2f}.")
        if len(time_run) != len(expansion_run):
            print(f"Unterschiedliche Zahl der Durchgänge: {len(time_run)} / {len(expansion_run)}")
        elif time_run:
            print(f"Größte absolute Abweichung in a oder Omega_X: {max_difference:.2e}")


if __name__ == "__main__":
    main()
