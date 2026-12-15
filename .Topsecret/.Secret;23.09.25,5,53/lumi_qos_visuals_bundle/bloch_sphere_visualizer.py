import numpy as np
import matplotlib.pyplot as plt

def bloch_coords(theta, phi):
    """(x,y,z) on Bloch sphere for given theta, phi."""
    x = np.sin(theta) * np.cos(phi)
    y = np.sin(theta) * np.sin(phi)
    z = np.cos(theta)
    return x, y, z

def plot_bloch(theta, phi, title="Bloch Sphere"):
    # Sphere
    u, v = np.mgrid[0:2*np.pi:40j, 0:np.pi:20j]
    xs = np.cos(u)*np.sin(v)
    ys = np.sin(u)*np.sin(v)
    zs = np.cos(v)

    fig = plt.figure(figsize=(7,7))
    ax = fig.add_subplot(111, projection="3d")
    ax.plot_wireframe(xs, ys, zs, color="orange", alpha=0.3)

    # Axes and state
    x,y,z = bloch_coords(theta, phi)
    ax.quiver(0,0,0, x,y,z, color="red", linewidth=3)
    ax.scatter([x],[y],[z], color="red", s=60)

    # Phase circle
    circle_phi = np.linspace(0,2*np.pi,100)
    cx = np.sin(theta)*np.cos(circle_phi)
    cy = np.sin(theta)*np.sin(circle_phi)
    cz = np.ones_like(cx)*np.cos(theta)
    ax.plot(cx,cy,cz,"--",color="blue",alpha=0.5)

    ax.set_xlim([-1,1]); ax.set_ylim([-1,1]); ax.set_zlim([-1,1])
    ax.set_xlabel("X"); ax.set_ylabel("Y"); ax.set_zlabel("Z")
    ax.set_title(title)
    plt.show()

if __name__ == "__main__":
    plot_bloch(np.pi/2, 0, "Bloch Sphere: (|0>+|1>)/sqrt(2)")
