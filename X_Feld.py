"""Dimensionsloses Modell kollektiver Anregungen. Python 3 mit NumPy."""

import argparse

import numpy as np


CHANNELS = ("Quark-artig", "Gluon-artig", "Higgs-artig", "Lepton-artig")
BARE_STIFFNESS = np.array([0.64, 1.00, 1.44, 1.96])


def spectrum(coupling=0.65, higgs=0.4, magnetic=0.0):
    """Berechne den Ordnungsparameter und das Spektrum kleiner Schwingungen.

    Potential: V = r X²/2 + X⁴/4 + yᵀ K(X) y/2
    mit r = 1 - 2g und K(X) = D + X² L.
    y enthält vier effektive Antwortkanäle. L ist die gewichtete
    Laplace-Matrix der Kopplungen. Alle Größen sind dimensionslos.
    """
    if not all(0 <= value <= 1 for value in (coupling, higgs, magnetic)):
        raise ValueError("Alle Reglerwerte müssen zwischen 0 und 1 liegen.")

    curvature = 1 - 2 * coupling
    order = np.sqrt(max(0, -curvature))
    order_stiffness = curvature + 3 * order**2

    # Die Kanten erzeugen positive Beiträge w (y_i - y_j)² zum Potential.
    links = (
        (0, 1, coupling),
        (0, 2, higgs),
        (2, 3, higgs / 2),
        (0, 3, magnetic / 2),
    )
    stiffness = np.diag(BARE_STIFFNESS)
    for i, j, weight in links:
        term = order**2 * weight
        stiffness[i, i] += term
        stiffness[j, j] += term
        stiffness[i, j] -= term
        stiffness[j, i] -= term

    eigenvalues, eigenvectors = np.linalg.eigh(stiffness)
    return float(order), float(np.sqrt(order_stiffness)), np.sqrt(eigenvalues), eigenvectors**2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kopplung", type=float, default=0.65)
    parser.add_argument("--higgs", type=float, default=0.4)
    parser.add_argument("--magnetfeld", type=float, default=0.0)
    args = parser.parse_args()
    try:
        order, order_frequency, frequencies, weights = spectrum(
            args.kopplung, args.higgs, args.magnetfeld
        )
    except ValueError as error:
        parser.error(str(error))
    print(f"X = {order:.3f}   Frequenz der X-Anregung = {order_frequency:.3f}")
    for index, frequency in enumerate(frequencies):
        parts = ", ".join(
            f"{name} {weight:.1%}" for name, weight in zip(CHANNELS, weights[:, index])
        )
        print(f"Mode {index + 1}   ω = {frequency:.3f}   {parts}")


if __name__ == "__main__":
    main()
