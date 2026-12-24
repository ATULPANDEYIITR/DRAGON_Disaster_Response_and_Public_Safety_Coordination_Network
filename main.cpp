#include <iostream>
#include <string_view>

int main(int argc, char** argv) {
    if (argc == 2 && std::string_view(argv[1]) == "--check") {
        std::cout << "DRAGON C++ companion check passed.\n";
        return 0;
    }

    if (argc > 1) {
        std::cerr << "Usage: dragon-cli [--check]\n";
        return 2;
    }

    std::cout << "DRAGON Disaster Response and Public Safety Coordination Network\n";
    std::cout << "Start the local web workspace with: python main.py\n";
    std::cout << "This companion executable does not dispatch responders or issue alerts.\n";
    return 0;
}
