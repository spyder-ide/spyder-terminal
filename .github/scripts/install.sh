#!/bin/bash -ex

# Install dependencies
if [ "$OS" = "windows" ]; then
    if [ "$SPYDER_QT_BINDING" = "pyside6"  ]; then
        conda install -q -y -c conda-forge --file requirements/windows_pyside6.txt
    elif [ "$SPYDER_QT_BINDING" = "pyqt6" ]; then
        conda install -q -y -c conda-forge --file requirements/windows_pyqt6.txt
    else
        conda install -q -y -c conda-forge --file requirements/windows.txt
    fi
elif [ "$SPYDER_QT_BINDING" = "pyside6" ]; then
    conda install -q -y -c conda-forge --file requirements/unix_pyside6.txt
elif [ "$SPYDER_QT_BINDING" = "pyqt6" ]; then
    conda install -q -y -c conda-forge --file requirements/unix_pyqt6.txt
else
    conda install -q -y -c conda-forge --file requirements/unix.txt
fi


# Install test dependencies
conda install -q -y -c conda-forge --file requirements/tests.txt

conda install -q codecov
